"""Gradio web front-end for HandWriteSim. The desktop GUI remains untouched."""
from __future__ import annotations

import os
import sys
import tempfile
import zipfile
from pathlib import Path

import gradio as gr
from PIL import Image

# Use the existing source tree without installing the desktop GUI dependencies.
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from handwritesim.core.engine import HandwritingEngine
from handwritesim.core.models import HandwritingParams


def _prepare(text, font_file, background_file, font_size, word_spacing,
             line_spacing, word_sigma, line_sigma, font_sigma,
             x_sigma, y_sigma, theta_sigma, color, seed):
    if not text or not text.strip():
        raise gr.Error("请先输入需要转换的文字。")
    if not font_file:
        raise gr.Error("请上传手写字体文件（TTF / TTC / OTF）。")

    work = Path(tempfile.mkdtemp(prefix="handsim-"))
    font_path = Path(font_file)
    bg_path = Path(background_file) if background_file else work / "white.png"
    if not background_file:
        Image.new("RGB", (1000, 1400), "white").save(bg_path)

    params = HandwritingParams(
        text=text,
        font_path=str(font_path),
        background_path=str(bg_path),
        font_size=int(font_size),
        word_spacing=int(word_spacing),
        line_spacing=int(line_spacing),
        word_spacing_sigma=int(word_sigma),
        line_spacing_sigma=int(line_sigma),
        font_size_sigma=int(font_sigma),
        perturb_x_sigma=int(x_sigma),
        perturb_y_sigma=int(y_sigma),
        perturb_theta_sigma=float(theta_sigma),
    )
    params.color = color or "#222222"
    params.validate()
    return work, params, seed


def preview(text, font_file, background_file, font_size, word_spacing,
            line_spacing, word_sigma, line_sigma, font_sigma,
            x_sigma, y_sigma, theta_sigma, color, seed):
    work, params, seed = _prepare(
        text, font_file, background_file, font_size, word_spacing,
        line_spacing, word_sigma, line_sigma, font_sigma,
        x_sigma, y_sigma, theta_sigma, color, seed
    )
    image = HandwritingEngine(seed=seed or None).render_preview(params)
    return image, "预览生成成功。提示：预览显示第一页；导出会生成全部页面。"


def export_files(text, font_file, background_file, font_size, word_spacing,
                 line_spacing, word_sigma, line_sigma, font_sigma,
                 x_sigma, y_sigma, theta_sigma, color, seed):
    work, params, seed = _prepare(
        text, font_file, background_file, font_size, word_spacing,
        line_spacing, word_sigma, line_sigma, font_sigma,
        x_sigma, y_sigma, theta_sigma, color, seed
    )
    engine = HandwritingEngine(seed=seed or None)
    png_dir = work / "pages"
    png_files = engine.save_all(params, png_dir)
    pdf_path = engine.save_pdf(params, work / "handwriting.pdf")
    zip_path = work / "handwriting-png.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in png_files:
            archive.write(path, arcname=path.name)
    return str(pdf_path), str(zip_path), f"完成：共生成 {len(png_files)} 页。"


with gr.Blocks(title="HandWriteSim 手写模拟器", theme=gr.themes.Soft()) as demo:
    gr.Markdown(
        "# HandWriteSim 在线手写模拟器\n"
        "把普通文字转换成带有自然笔迹变化的手写图片。上传字体和纸张背景，"
        "调整参数后预览，并导出 PDF 或 PNG。"
    )
    with gr.Row():
        with gr.Column(scale=3):
            text_input = gr.Textbox(
                label="输入文字", lines=12, placeholder="在这里粘贴或输入需要生成的内容……"
            )
            with gr.Row():
                font_input = gr.File(
                    label="手写字体（必需）", file_types=[".ttf", ".ttc", ".otf"],
                    type="filepath"
                )
                bg_input = gr.Image(
                    label="纸张背景（可选，不上传则使用白纸）",
                    type="filepath", sources=["upload"]
                )
            with gr.Accordion("排版与笔迹参数", open=True):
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
                    seed = gr.Number(value=42, precision=0, label="随机种子（相同种子可复现）")
            with gr.Row():
                preview_btn = gr.Button("生成预览", variant="primary")
                export_btn = gr.Button("导出全部页面", variant="secondary")
        with gr.Column(scale=2):
            preview_image = gr.Image(label="手写效果预览", type="pil")
            status = gr.Textbox(label="状态", interactive=False)

    inputs = [
        text_input, font_input, bg_input, font_size, word_spacing, line_spacing,
        word_sigma, line_sigma, font_sigma, x_sigma, y_sigma, theta_sigma,
        color, seed
    ]
    preview_btn.click(preview, inputs=inputs, outputs=[preview_image, status])
    with gr.Row():
        pdf_output = gr.File(label="下载 PDF")
        png_output = gr.File(label="下载 PNG 压缩包")
    export_btn.click(
        export_files, inputs=inputs, outputs=[pdf_output, png_output, status]
    )
    gr.Markdown(
        "**说明：** 请使用你有权使用的字体文件。网页版本先提供文本转手写、"
        "背景图、基础排版扰动和 PDF/PNG 导出；原桌面版的 Word/PDF 底图导入、"
        "框选区域、格子识别等高级交互功能暂未移植。"
    )

if __name__ == "__main__":
    demo.queue().launch(server_name="0.0.0.0", server_port=int(os.getenv("PORT", "7860")))
