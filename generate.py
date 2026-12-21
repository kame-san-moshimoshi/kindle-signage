import json
import urllib.request
from urllib.parse import urlencode
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont

# 和歌山県海南市周辺の座標 (Open-Meteo API)
params = urlencode({
    "latitude": 34.1553,
    "longitude": 135.2092,
    "current": "temperature_2m,weather_code",
    "hourly": "temperature_2m,precipitation_probability,weather_code",
    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
    "timezone": "Asia/Tokyo",
    "forecast_days": 5,
})
WEATHER_URL = f"https://api.open-meteo.com/v1/forecast?{params}"
NEWS_RSS_URL = "https://news.web.nhk/n-data/conf/na/rss/cat0.xml"
FX_URL = "https://open.er-api.com/v6/latest/USD"

WMO_CODES = {
    0: "快晴", 1: "晴れ", 2: "一部曇", 3: "曇り",
    45: "霧", 48: "霧氷", 51: "小雨", 53: "霧雨", 55: "強霧雨",
    61: "弱雨", 63: "雨", 65: "大雨", 71: "小雪", 73: "雪", 75: "大雪",
    80: "にわか雨", 81: "強雨", 82: "豪雨", 95: "雷雨"
}
WEEKDAYS = ["月", "火", "水", "木", "金", "土", "日"]


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as res:
        return json.loads(res.read().decode("utf-8"))


def fetch_news(url, limit=6):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as res:
        xml_data = res.read()
    root = ET.fromstring(xml_data)
    items = []
    for item in root.findall(".//item")[:limit]:
        title = item.findtext("title", "").strip()
        if title:
            items.append(title)
    return items


def wrap_text(text, max_chars=27):
    lines = [text[i:i + max_chars] for i in range(0, len(text), max_chars)]
    if len(lines) > 2:
        lines = lines[:2]
        lines[1] = lines[1][:-1] + "…"
    return lines


def fmt_pop(val):
    return f"{val}%" if val is not None else "--%"


def main():
    w = fetch_json(WEATHER_URL)

    try:
        news_list = fetch_news(NEWS_RSS_URL, limit=6)
    except Exception:
        news_list = ["ニュースを取得できませんでした"]

    try:
        fx = fetch_json(FX_URL)
        usd_jpy = f"1ドル = {fx['rates']['JPY']:.2f}円"
    except Exception:
        usd_jpy = ""

    jst = timezone(timedelta(hours=9))
    now_dt = datetime.now(jst)
    now_wd = WEEKDAYS[now_dt.weekday()]
    now_str = now_dt.strftime(f"%m/%d({now_wd}) %H:%M更新")

    img = Image.new("L", (600, 800), 255)
    draw = ImageDraw.Draw(img)

    font_path = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
    f_xs = ImageFont.truetype(font_path, 16)
    f_sm = ImageFont.truetype(font_path, 19)
    f_md = ImageFont.truetype(font_path, 22)
    f_lg = ImageFont.truetype(font_path, 40)
    f_temp = ImageFont.truetype(font_path, 52)

    # ヘッダー（更新日時は右揃え）
    draw.text((20, 16), "和歌山・海南市 ダッシュボード", font=f_md, fill=0)
    draw.text((580, 20), now_str, font=f_xs, fill=60, anchor="ra")
    draw.line([(20, 50), (580, 50)], fill=0, width=3)

    # 現在の天気 + 為替
    cur = w["current"]
    daily = w["daily"]
    cur_w = WMO_CODES.get(cur["weather_code"], "不明")
    cur_t = f"{cur['temperature_2m']:.1f}°C"
    max_t = f"{daily['temperature_2m_max'][0]:.0f}°"
    min_t = f"{daily['temperature_2m_min'][0]:.0f}°"
    pop = fmt_pop(daily["precipitation_probability_max"][0])

    draw.text((24, 66), cur_w, font=f_lg, fill=0)
    draw.text((205, 60), cur_t, font=f_temp, fill=0)
    draw.text((580, 66), f"最高 {max_t} / 最低 {min_t}", font=f_sm, fill=0, anchor="ra")
    draw.text((580, 94), f"降水確率 {pop}", font=f_sm, fill=0, anchor="ra")
    if usd_jpy:
        draw.text((580, 122), usd_jpy, font=f_xs, fill=50, anchor="ra")

    # 3時間ごとの予報（現在時刻から4スロット）
    draw.line([(20, 152), (580, 152)], fill=120, width=1)
    hourly = w["hourly"]
    cur_hour_str = now_dt.strftime("%Y-%m-%dT%H:00")
    start_idx = 0
    for i, t_str in enumerate(hourly["time"]):
        if t_str >= cur_hour_str:
            start_idx = i
            break

    for col in range(4):
        idx = start_idx + (col * 3)
        if idx < len(hourly["time"]):
            x = 24 + col * 140
            hh = hourly["time"][idx][-5:]
            hw = WMO_CODES.get(hourly["weather_code"][idx], "-")
            ht = f"{hourly['temperature_2m'][idx]:.0f}°"
            hp = fmt_pop(hourly["precipitation_probability"][idx])
            draw.text((x, 160), f"{hh} {hw}", font=f_xs, fill=0)
            draw.text((x, 182), f"{ht} / 降{hp}", font=f_sm, fill=40)

    # 週間予報（明日〜4日後）
    draw.line([(20, 214), (580, 214)], fill=120, width=1)
    for col in range(4):
        d_idx = col + 1
        x = 24 + col * 140
        dt_obj = datetime.strptime(daily["time"][d_idx], "%Y-%m-%d")
        d_label = f"{dt_obj.month}/{dt_obj.day}({WEEKDAYS[dt_obj.weekday()]})"
        dw = WMO_CODES.get(daily["weather_code"][d_idx], "-")
        dmax = f"{daily['temperature_2m_max'][d_idx]:.0f}"
        dmin = f"{daily['temperature_2m_min'][d_idx]:.0f}"
        draw.text((x, 222), f"{d_label} {dw}", font=f_xs, fill=0)
        draw.text((x, 244), f"{dmax}°/{dmin}°", font=f_sm, fill=40)

    draw.line([(20, 278), (580, 278)], fill=0, width=3)

    # NHK 主要ニュース（最大6件）
    draw.text((20, 288), "■ NHK 主要ニュース", font=f_md, fill=0)
    y = 324
    for title in news_list:
        lines = wrap_text(f"・{title}", max_chars=27)
        for line in lines:
            draw.text((20, y), line, font=f_sm, fill=0)
            y += 26
        y += 10
        if y > 775:
            break

    img.save("dash.png", "PNG")


if __name__ == "__main__":
    main()
