"""
多主题真实摄影图 + 矢量兜底 SVG 拼图滑块生成器
优先从 stock_api/assets/slider_bg/ 加载真实动物与风景照片，
通过 SVG <clipPath> 实现零依赖异形拼图抠图与对齐校验。
"""
import base64
from pathlib import Path
import random
from typing import Callable, Dict, List, Tuple

CANVAS_WIDTH = 320
CANVAS_HEIGHT = 160
PIECE_SIZE = 48

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets" / "slider_bg"
_MIME_MAP = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

# 48x48 局部坐标系下的异形拼图轮廓（用于 clipPath 与缺口/拼图描边）
PIECE_SHAPES: Dict[str, str] = {
    "jigsaw": (
        "M8,8 H19 C19,3 29,3 29,8 H40 V19 C45,19 45,29 40,29 V40 "
        "H29 C29,35 19,35 19,40 H8 V29 C13,29 13,19 8,19 Z"
    ),
    "cat": (
        "M9,18 L12,5 L20,13 C22.5,12.2 25.5,12.2 28,13 L36,5 L39,18 "
        "C42,22 42,31 38,36 C34,41 29,43 24,43 C19,43 14,41 10,36 C6,31 6,22 9,18 Z"
    ),
    "fish": (
        "M43,13 L34,21 C30,15 23,12 16,13 C9,14 4,19 4,24 C4,29 9,34 16,35 "
        "C23,36 30,33 34,27 L43,35 L40,24 Z"
    ),
    "rocket": (
        "M24,3 C31,10 34,19 33,29 L39,36 L32,37 L29,43 L24,39 L19,43 "
        "L16,37 L9,36 L15,29 C14,19 17,10 24,3 Z"
    ),
    "star": (
        "M24,4 L29.6,15.6 L42.4,17.4 L33.2,26.4 L35.4,39.2 L24,33.1 "
        "L12.6,39.2 L14.8,26.4 L5.6,17.4 L18.4,15.6 Z"
    ),
    "shield": (
        "M24,4 L41,10 V23 C41,33 33,40 24,44 C15,40 7,33 7,23 V10 Z"
    ),
    "butterfly": (
        "M24,18 C19,8 7,7 6,17 C5,24 12,26 16,26 C10,29 8,37 14,41 "
        "C19,44 23,38 24,32 C25,38 29,44 34,41 C40,37 38,29 32,26 "
        "C36,26 43,24 42,17 C41,7 29,8 24,18 Z"
    ),
    "pine": (
        "M24,4 L36,18 H29 L39,30 H31 L41,39 H27 V45 H21 V39 H7 L17,30 H9 L19,18 H12 Z"
    ),
}


def _load_photo_backgrounds() -> Dict[str, str]:
    """启动时一次性加载本地真实图片库到内存 Data URI 缓存，避免请求期间同步文件 I/O"""
    loaded: Dict[str, str] = {}
    if not _ASSETS_DIR.is_dir():
        return loaded
    for path in sorted(_ASSETS_DIR.iterdir()):
        mime = _MIME_MAP.get(path.suffix.lower())
        if not path.is_file() or not mime:
            continue
        raw = path.read_bytes()
        if not raw:
            continue
        b64 = base64.b64encode(raw).decode("ascii")
        loaded[path.stem] = f"data:{mime};base64,{b64}"
    return loaded


_PHOTO_BG_CACHE: Dict[str, str] = _load_photo_backgrounds()


def _fallback_vector_scene(rng: random.Random) -> str:
    """当本地图片目录为空时的零依赖矢量兜底"""
    bars: List[str] = []
    for idx in range(18):
        bx = 12 + idx * 17
        bh = rng.randint(18, 86)
        by = rng.randint(20, CANVAS_HEIGHT - bh - 12)
        fill = "#38bdf8" if idx % 2 == 0 else "#34d399"
        bars.append(f'<rect x="{bx}" y="{by}" width="6" height="{bh}" rx="2" fill="{fill}" opacity="0.32"/>')
    return (
        '<defs><linearGradient id="bgGrad" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#0f172a"/><stop offset="100%" stop-color="#1e293b"/>'
        '</linearGradient></defs>'
        '<rect width="320" height="160" fill="url(#bgGrad)"/>'
        + "".join(bars)
    )


SCENE_BUILDERS: Dict[str, Callable[[random.Random], str]] = {
    "fallback_vector": _fallback_vector_scene,
}


def list_available_scenes() -> List[str]:
    """返回当前可用的滑块背景名称列表"""
    if _PHOTO_BG_CACHE:
        return list(_PHOTO_BG_CACHE.keys())
    return list(SCENE_BUILDERS.keys())


def build_slider_svg_pair(
    target_x: int,
    target_y: int,
    rng: random.Random | None = None,
) -> Tuple[str, str, str, str]:
    """
    随机挑选真实摄影底图与异形轮廓，生成背景与拼图块 SVG Data URI。
    返回: (bg_data_uri, piece_data_uri, scene_name, shape_name)
    """
    r = rng or random
    shape_name = r.choice(list(PIECE_SHAPES.keys()))
    shape_path = PIECE_SHAPES[shape_name]

    if _PHOTO_BG_CACHE:
        scene_name = r.choice(list(_PHOTO_BG_CACHE.keys()))
        photo_uri = _PHOTO_BG_CACHE[scene_name]
        scene_body = (
            f'<image href="{photo_uri}" x="0" y="0" '
            f'width="{CANVAS_WIDTH}" height="{CANVAS_HEIGHT}" '
            'preserveAspectRatio="xMidYMid slice"/>'
        )
    else:
        scene_name = "fallback_vector"
        scene_body = _fallback_vector_scene(r)

    bg_svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_WIDTH}" height="{CANVAS_HEIGHT}" '
        f'viewBox="0 0 {CANVAS_WIDTH} {CANVAS_HEIGHT}">'
        + scene_body
        + f'<g transform="translate({target_x},{target_y})">'
        + f'<path d="{shape_path}" fill="#020617" fill-opacity="0.62" '
        + 'stroke="#ffffff" stroke-opacity="0.88" stroke-width="1.8" stroke-dasharray="3 2"/>'
        + "</g></svg>"
    )

    piece_svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{PIECE_SIZE}" height="{PIECE_SIZE}" '
        f'viewBox="0 0 {PIECE_SIZE} {PIECE_SIZE}">'
        "<defs>"
        f'<clipPath id="pieceClip"><path d="{shape_path}"/></clipPath>'
        "</defs>"
        '<g clip-path="url(#pieceClip)">'
        f'<g transform="translate({-target_x},{-target_y})">{scene_body}</g>'
        "</g>"
        f'<path d="{shape_path}" fill="none" stroke="#ffffff" stroke-opacity="0.92" stroke-width="2"/>'
        "</svg>"
    )

    bg_uri = "data:image/svg+xml;base64," + base64.b64encode(bg_svg.encode("utf-8")).decode("ascii")
    piece_uri = "data:image/svg+xml;base64," + base64.b64encode(piece_svg.encode("utf-8")).decode("ascii")
    return bg_uri, piece_uri, scene_name, shape_name
