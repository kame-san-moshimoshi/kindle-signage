import json
import math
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

# Kindle本体の向きに合わせて回転が必要な場合に変更（0 / 90 / 270）
ROTATE_DEG = 0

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


def fmt_pop(val):
    return f"{val}%" if val is not None else "--%"


def wrap_text(text, max_chars=39):
    lines = [text[i:i + max_chars] for i in range(0, len(text), max_chars)]
    if len(lines) > 2:
        lines = lines[:2]
        lines[1] = lines[1][:-1] + "…"
    return lines


def draw_sun(draw, cx, cy, r, width=3):
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255, outline=0, width=width)
    for deg in range(0, 360, 45):
        rad = math.radians(deg)
        x1 = cx + math.cos(rad) * (r + r * 0.35)
        y1 = cy + math.sin(rad) * (r + r * 0.35)
        x2 = cx + math.cos(rad) * (r + r * 0.72)
        y2 = cy + math.sin(rad) * (r + r * 0.72)
        draw.line([(x1, y1), (x2, y2)], fill=0, width=width)


def draw_cloud(draw, cx, cy, s, width=3, fill=255):
    # シンプルな雲の形（円＋下部フラット）
    draw.ellipse([cx - s * 0.9, cy - s * 0.25, cx - s * 0.1, cy + s * 0.45], fill=fill, outline=0, width=width)
    draw.ellipse([cx - s * 0.45, cy - s * 0.65, cx + s * 0.35, cy + s * 0.25], fill=fill, outline=0, width=width)
    draw.ellipse([cx + s * 0.05, cy - s * 0.3, cx + s * 0.9, cy + s * 0.45], fill=fill, outline=0, width=width)
    # 内部の重なり線を白で消して底線を描く
    draw.rectangle([cx - s * 0.52, cy - s * 0.1, cx + s * 0.52, cy + s * 0.42], fill=fill)
    draw.ellipse([cx - s * 0.38, cy - s * 0.55, cx + s * 0.28, cy + s * 0.18], fill=fill)
    draw.line([(cx - s * 0.55, cy + s * 0.44), (cx + s * 0.55, cy + s * 0.44)], fill=0, width=width)


def draw_weather_icon(draw, code, cx, cy, size=24):
    """フォント依存のない図形ベースの天気アイコン"""
    lw = max(2, int(size / 9))
    if code in (0, 1):  # 快晴・晴れ
        draw_sun(draw, cx, cy, size * 0.46, width=lw)
    elif code == 2:  # 一部曇
        draw_sun(draw, cx + size * 0.32, cy - size * 0.28, size * 0.28, width=lw)
        draw_cloud(draw, cx - size * 0.08, cy + size * 0.14, size * 0.72, width=lw)
    elif code in (51, 53, 55, 61, 63, 65, 80, 81, 82):  # 雨
        draw_cloud(draw, cx, cy - size * 0.12, size * 0.72, width=lw)
        for dx in (-0.35, 0.0, 0.35):
            rx = cx + dx * size
            draw.line([(rx, cy + size * 0.38), (rx - size * 0.14, cy + size * 0.72)], fill=0, width=lw)
    elif code in (71, 73, 75):  # 雪
        draw_cloud(draw, cx, cy - size * 0.12, size * 0.72, width=lw)
        for dx in (-0.34, 0.0, 0.34):
            sx = cx + dx * size
            sy = cy + size * 0.56
            dr = max(2, int(size * 0.09))
            draw.ellipse([sx - dr, sy - dr, sx + dr, sy + dr], fill=0)
    elif code == 95:  # 雷雨
        draw_cloud(draw, cx, cy - size * 0.15, size * 0.72, width=lw)
        pts = [
            (cx + size * 0.06, cy + size * 0.26),
            (cx - size * 0.16, cy + size * 0.54),
            (cx + size * 0.04, cy + size * 0.54),
            (cx - size * 0.14, cy + size * 0.84),
        ]
        draw.line(pts, fill=0, width=lw)
    else:  # 曇り・霧など
        draw_cloud(draw, cx, cy + size * 0.05, size * 0.78, width=lw)


def main():
    w = fetch_json(WEATHER_URL)

    try:
        news_list = fetch_news(NEWS_RSS_URL, limit=6)
    except Exception:
        news_list = ["ニュースを取得できませんでした"]

    try:
        fx = fetch_json(FX_URL)
        usd_jpy = f"$1 = ¥{fx['rates']['JPY']:.2f}"
    except Exception:
        usd_jpy = ""

    jst = timezone(timedelta(hours=9))
    now_dt = datetime.now(jst)
    now_wd = WEEKDAYS[now_dt.weekday()]
    now_str = now_dt.strftime(f"%Y/%m/%d({now_wd}) %H:%M 更新")

    # 横向き 800x600（グレースケール）
    img = Image.new("L", (800, 600), 255)
    draw = ImageDraw.Draw(img)

    font_path = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
    f_xs = ImageFont.truetype(font_path, 14)
    f_sm = ImageFont.truetype(font_path, 17)
    f_md = ImageFont.truetype(font_path, 19)
    f_lg = ImageFont.truetype(font_path, 24)
    f_xl = ImageFont.truetype(font_path, 28)
    f_temp = ImageFont.truetype(font_path, 54)

    # ===== ヘッダー =====
    draw.text((20, 18), "和歌山・海南市", font=f_xl, fill=0, anchor="lm")
    draw.text((216, 20), "天気 & ニュース", font=f_sm, fill=70, anchor="lm")

    if usd_jpy:
        draw.rounded_rectangle([502, 10, 626, 36], radius=6, fill=235, outline=0, width=1)
        draw.text((564, 23), usd_jpy, font=f_xs, fill=0, anchor="mm")

    draw.text((780, 23), now_str, font=f_xs, fill=50, anchor="rm")
    draw.line([(20, 46), (780, 46)], fill=0, width=2)

    # ===== 上段 左カード：現在の天気 =====
    cur = w["current"]
    daily = w["daily"]
    cur_code = cur["weather_code"]
    cur_w = WMO_CODES.get(cur_code, "不明")
    cur_t = f"{cur['temperature_2m']:.1f}"
    max_t = f"{daily['temperature_2m_max'][0]:.0f}°"
    min_t = f"{daily['temperature_2m_min'][0]:.0f}°"
    pop = fmt_pop(daily["precipitation_probability_max"][0])

    draw.rounded_rectangle([20, 58, 308, 256], radius=10, fill=255, outline=0, width=2)
    draw.text((36, 76), "現在の天気", font=f_xs, fill=60, anchor="lm")

    # アイコン + 気温 + 天気名
    draw_weather_icon(draw, cur_code, 78, 128, size=34)
    draw.text((130, 118), f"{cur_t}°", font=f_temp, fill=0, anchor="lm")
    draw.text((132, 162), cur_w, font=f_lg, fill=0, anchor="lm")

    # 下段の補足情報（最高 / 最低 / 降水確率）
    draw.line([(36, 192), (292, 192)], fill=180, width=1)
    draw.text((36, 224), f"最高 {max_t}", font=f_sm, fill=0, anchor="lm")
    draw.text((118, 224), "/", font=f_sm, fill=120, anchor="mm")
    draw.text((132, 224), f"最低 {min_t}", font=f_sm, fill=0, anchor="lm")
    draw.text((292, 224), f"降水 {pop}", font=f_sm, fill=0, anchor="rm")

    # ===== 上段 右カード：3時間予報 + 週間予報 =====
    draw.rounded_rectangle([322, 58, 780, 256], radius=10, fill=255, outline=0, width=2)
    draw.text((338, 76), "3時間ごとの予報", font=f_xs, fill=60, anchor="lm")

    hourly = w["hourly"]
    cur_hour_str = now_dt.strftime("%Y-%m-%dT%H:00")
    start_idx = 0
    for i, t_str in enumerate(hourly["time"]):
        if t_str >= cur_hour_str:
            start_idx = i
            break

    col_w = 110
    for col in range(4):
        idx = start_idx + (col * 3)
        if idx < len(hourly["time"]):
            cx = 330 + col * col_w + col_w // 2
            hh = hourly["time"][idx][-5:]
            h_code = hourly["weather_code"][idx]
            ht = f"{hourly['temperature_2m'][idx]:.0f}°"
            hp = fmt_pop(hourly["precipitation_probability"][idx])

            draw.text((cx, 98), hh, font=f_xs, fill=0, anchor="mm")
            draw_weather_icon(draw, h_code, cx - 22, 126, size=15)
            draw.text((cx + 16, 126), ht, font=f_md, fill=0, anchor="mm")
            draw.text((cx, 148), f"降{hp}", font=f_xs, fill=70, anchor="mm")
            if col < 3:
                draw.line([(cx + col_w // 2, 92), (cx + col_w // 2, 154)], fill=215, width=1)

    draw.line([(338, 166), (764, 166)], fill=160, width=1)
    draw.text((338, 182), "週間予報", font=f_xs, fill=60, anchor="lm")

    for col in range(4):
        d_idx = col + 1
        cx = 330 + col * col_w + col_w // 2
        dt_obj = datetime.strptime(daily["time"][d_idx], "%Y-%m-%d")
        d_label = f"{dt_obj.month}/{dt_obj.day}({WEEKDAYS[dt_obj.weekday()]})"
        d_code = daily["weather_code"][d_idx]
        dmax = f"{daily['temperature_2m_max'][d_idx]:.0f}°"
        dmin = f"{daily['temperature_2m_min'][d_idx]:.0f}°"

        draw.text((cx, 202), d_label, font=f_xs, fill=0, anchor="mm")
        draw_weather_icon(draw, d_code, cx - 26, 232, size=14)
        draw.text((cx + 18, 232), f"{dmax}/{dmin}", font=f_xs, fill=0, anchor="mm")
        if col < 3:
            draw.line([(cx + col_w // 2, 194), (cx + col_w // 2, 248)], fill=215, width=1)

    # ===== 下段：NHK 主要ニュース =====
    draw.rounded_rectangle([20, 272, 780, 582], radius=10, fill=255, outline=0, width=2)
    # 黒帯ヘッダー（視認性を高めるアクセント）
    draw.rounded_rectangle([20, 272, 780, 308], radius=10, fill=0)
    draw.rectangle([20, 294, 780, 308], fill=0)  # 下側の角を直角に埋める
    draw.text((36, 290), "NHK 主要ニュース", font=f_md, fill=255, anchor="lm")
    draw.text((764, 290), "TOP 6", font=f_xs, fill=210, anchor="rm")

    y = 322
    for i, title in enumerate(news_list):
        if y > 556:
            break
        lines = wrap_text(title, max_chars=39)
        # 左に丸番号バッジ
        draw.ellipse([36, y + 2, 58, y + 24], fill=0)
        draw.text((47, y + 13), str(i + 1), font=f_xs, fill=255, anchor="mm")

        for line in lines:
            draw.text((68, y + 1), line, font=f_sm, fill=0)
            y += 23

        y += 10
        if i < len(news_list) - 1 and y < 556:
            draw.line([(36, y - 5), (764, y - 5)], fill=220, width=1)
            y += 4

    # Kindleの縦画面ネイティブに合わせる場合は ROTATE_DEG を 90 か 270 に変更
    if ROTATE_DEG != 0:
        img = img.rotate(ROTATE_DEG, expand=True)

    img.save("dash.png", "PNG")


if __name__ == "__main__":
    main()
