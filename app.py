"""Gradio web front-end with bundled-style presets and default paper choices."""
from __future__ import annotations
import os, sys, tempfile, zipfile, urllib.request
from pathlib import Path
import gradio as gr
from PIL import Image

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from handwritesim.core.engine import HandwritingEngine
from handwritesim.core.models import HandwritingParams

FONT_DIR = ROOT / "assets" / "fonts"
BG_DIR = ROOT / "backgrounds"
FONT_DIR.mkdir(parents=True, exist_ok=True)

# SIL Open Font License fonts from Google Fonts. Downloaded once and cached in the app container.
BUILTIN_FONTS = {
    "马善政楷书（毛笔手写）": ("MaShanZheng-Regular.ttf", "https://raw.githubusercontent.com/google/fonts/main/ofl/mashanzheng/MaShanZheng-Regular.ttf"),
    "志莽行书（潇洒行书）": ("ZhiMangXing-Regular.ttf", "https://raw.githubusercontent.com/google/fonts/main/ofl/zhimangxing/ZhiMangXing-Regular.ttf"),
}
def ensure_fonts():
    result = {}
    for label, (filename, url) in BUILTIN_FONTS.items():
        path = FONT_DIR / filename
        if not path.exists() or path.stat().st_size < 10000:
            try:
                urllib.request.urlretrieve(url, path)
            except Exception:
                continue
        if path.exists() and path.stat().st_size >= 10000:
            result[label] = str(path)
    return result

FONT_PATHS = ensure_fonts()
FONT_CHOICES = list(FONT_PATHS.keys())
BACKGROUND_FILES = sorted([p for p in BG_DIR.glob("*") if p.suffix.lower() in {".png",".jpg",".jpeg",".webp",".bmp"}])
BACKGROUND_CHOICES = {p.name: str(p) for p in BACKGROUND_FILES}
DEFAULT_BACKGROUND = next((n for n in ["A4本子.webp", "实线信纸.webp", "A4纯白.webp"] if n in BACKGROUND_CHOICES), (BACKGROUND_FILES[0].name if BACKGROUND_FILES else None))

def _prepare(text, builtin_font, custom_font, builtin_bg, custom_bg, font_size,
             word_spacing, line_spacing, word_sigma, line_sigma, font_sigma,
             x_sigma, y_sigma, theta_sigma, color, seed):
    if not text or not text.strip():
        raise gr.Error("请先输入需要转换的文字。")
    font_path = custom_font or FONT_PATHS.get(builtin_font)
    if not font_path:
        raise gr.Error("内置字体暂时未加载成功，请上传自己的 TTF / TTC / OTF 字体。")
    work = Path(tempfile.mkdtemp(prefix="handsim-"))
    bg_path = custom_bg or BACKGROUND_CHOICES.get(builtin_bg)
    if not bg_path:
        bg_path = work / "white.png"
        Image.new("RGB", (1000, 1400), "white").save(bg_path)
    params = HandwritingParams(
        text=text, font_path=str(font_path), background_path=str(bg_path),
        font_size=int(font_size), word_spacing=int(word_spacing), line_spacing=int(line_spacing),
        word_spacing_sigma=int(word_sigma), line_spacing_sigma=int(line_sigma),
        font_size_sigma=int(font_sigma), perturb_x_sigma=int(x_sigma),
        perturb_y_sigma=int(y_sigma), perturb_theta_sigma=float(theta_sigma),
    )
    params.color = color or "#222222"
    params.validate()
    return work, params, seed

def preview(text, builtin_font, custom_font, builtin_bg, custom_bg, font_size,
            word_spacing, line_spacing, word_sigma, line_sigma, font_sigma,
            x_sigma, y_sigma, theta_sigma, color, seed):
    _, params, seed = _prepare(text, builtin_font, custom_font, builtin_bg, custom_bg,
        font_size, word_spacing, line_spacing, word_sigma, line_sigma, font_sigma,
        x_sigma, y_sigma, theta_sigma, color, seed)
    image = HandwritingEngine(seed=seed or None).render_preview(params)
    return image, "预览生成成功。导出会生成全部页面。"

def export_files(text, builtin_font, custom_font, builtin_bg, custom_bg, font_size,
                 word_spacing, line_spacing, word_sigma, line_sigma, font_sigma,
                 x_sigma, y_sigma, theta_sigma, color, seed):
    work, params, seed = _prepare(text, builtin_font, custom_font, builtin_bg, custom_bg,
        font_size, word_spacing, line_spacing, word_sigma, line_sigma, font_sigma,
        x_sigma, y_sigma, theta_sigma, color, seed)
    engine = HandwritingEngine(seed=seed or None)
    png_files = engine.save_all(params, work / "pages")
    pdf_path = engine.save_pdf(params, work / "handwriting.pdf")
    zip_path = work / "handwriting-png.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in png_files:
            archive.write(path, arcname=path.name)
    return str(pdf_path), str(zip_path), f"完成：共生成 {len(png_files)} 页。"

with gr.Blocks(title="HandWriteSim 手写模拟器", theme=gr.themes.Soft()) as demo:
    gr.Markdown("# HandWriteSim 在线手写模拟器\n打开即可使用内置字体和纸张；也可上传自己的字体、背景。")
    with gr.Row():
        with gr.Column(scale=3):
            text_input = gr.Textbox(label="输入文字", lines=12, placeholder="在这里粘贴或输入需要生成的内容……")
            with gr.Row():
                font_choice = gr.Dropdown(choices=FONT_CHOICES, value=(FONT_CHOICES[0] if FONT_CHOICES else None), label="内置手写字体", info="默认已选字体；上传自定义字体后优先使用上传文件。")
                font_upload = gr.File(label="自定义字体（可选）", file_types=[".ttf",".ttc",".otf"], type="filepath")
            with gr.Row():
                bg_choice = gr.Dropdown(choices=list(BACKGROUND_CHOICES.keys()), value=DEFAULT_BACKGROUND, label="内置纸张背景", info="已预置 A4 本子、信纸、作文格子等背景。")
                bg_upload = gr.Image(label="自定义背景（可选）", type="filepath", sources=["upload"])
            with gr.Accordion("排版与笔迹参数", open=False):
                with gr.Row():
                    font_size = gr.Slider(12, 100, value=36, step=1, label="字号")
                    word_spacing = gr.Slider(0, 40, value=5, step=1, label="字间距")
                    line_spacing = gr.Slider(10, 150, value=48, step=1, label="行距")
                with gr.Row():
                    word_sigma = gr.Slider(0, 12, value=2, step=1, label="字间距随机")
                    line_sigma = gr.Slider(0, 12, value=2, step=1, label="行距随机")
                    font_sigma = gr.Slider(0, 12, value=2, step=1, label="字号随机")
                with gr.Row():
                    x_sigma = gr.Slider(0, 12, value=2, step=1, label="笔迹水平扰动")
                    y_sigma = gr.Slider(0, 12, value=2, step=1, label="笔迹垂直扰动")
                    theta_sigma = gr.Slider(0, 0.3, value=0.05, step=0.01, label="笔迹旋转扰动")
                with gr.Row():
                    color = gr.ColorPicker(value="#222222", label="文字颜色")
                    seed = gr.Number(value=42, precision=0, label="随机种子")
            with gr.Row():
                preview_btn = gr.Button("生成预览", variant="primary")
                export_btn = gr.Button("导出全部页面", variant="secondary")
        with gr.Column(scale=2):
            preview_image = gr.Image(label="手写效果预览", type="pil")
            status = gr.Textbox(label="状态", interactive=False)
    inputs = [text_input, font_choice, font_upload, bg_choice, bg_upload, font_size, word_spacing,
        line_spacing, word_sigma, line_sigma, font_sigma, x_sigma, y_sigma, theta_sigma, color, seed]
    preview_btn.click(preview, inputs=inputs, outputs=[preview_image, status])
    with gr.Row():
        pdf_output = gr.File(label="下载 PDF")
        png_output = gr.File(label="下载 PNG 压缩包")
    export_btn.click(export_files, inputs=inputs, outputs=[pdf_output, png_output, status])
    gr.Markdown("内置字体采用 SIL Open Font License 开源字体；如需特殊字体可自行上传。上传字体优先于内置字体，上传背景优先于内置纸张。")

if __name__ == "__main__":
    demo.queue().launch(server_name="0.0.0.0", server_port=int(os.getenv("PORT", "7860")))
