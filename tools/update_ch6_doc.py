# -*- coding: utf-8 -*-
from pathlib import Path
import shutil

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


SOURCE = Path("D:/桌面/初稿/第六章.docx")
OUTPUT = Path("D:/桌面/初稿/chapter6_compare.docx")
BACKUP = Path("D:/桌面/初稿/chapter6_backup_before_compare.docx")


def set_run_font(run, name="宋体", size=10.5, bold=False):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold


def format_para(paragraph, kind="body"):
    fmt = paragraph.paragraph_format
    fmt.line_spacing = 1.5
    fmt.space_after = Pt(0)
    fmt.space_before = Pt(0)

    if kind == "chapter":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fmt.first_line_indent = Cm(0)
        for run in paragraph.runs:
            set_run_font(run, "黑体", 16, True)
    elif kind == "section":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        fmt.first_line_indent = Cm(0)
        for run in paragraph.runs:
            set_run_font(run, "黑体", 14, True)
    elif kind in {"caption", "placeholder"}:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fmt.first_line_indent = Cm(0)
        for run in paragraph.runs:
            set_run_font(run, "宋体", 10.5, False)
    else:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        fmt.first_line_indent = Cm(0.74)
        for run in paragraph.runs:
            set_run_font(run, "宋体", 10.5, False)


def set_cell_text(cell, text, bold=False):
    cell.text = ""
    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.line_spacing = 1.0
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run(text)
    set_run_font(run, "宋体", 9.5, bold)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def main():
    if not BACKUP.exists():
        shutil.copy2(SOURCE, BACKUP)

    doc = Document(str(SOURCE))
    body = doc._body._element

    # Locate body chapter 6, not the table-of-contents entry.
    ch6_indices = [
        i for i, paragraph in enumerate(doc.paragraphs)
        if paragraph.text.strip().startswith("第六章")
    ]
    if not ch6_indices:
        raise RuntimeError("Cannot find 第六章")
    ch6_idx = ch6_indices[-1]
    ch7_idx = next(
        i for i in range(ch6_idx + 1, len(doc.paragraphs))
        if doc.paragraphs[i].text.strip().startswith("第七章")
    )

    start_el = doc.paragraphs[ch6_idx]._element
    end_el = doc.paragraphs[ch7_idx]._element
    children = list(body)
    start = children.index(start_el)
    end = children.index(end_el)
    for element in children[start:end]:
        body.remove(element)

    def move_before_ch7(element):
        body.remove(element)
        body.insert(list(body).index(end_el), element)

    def add_para(text, kind="body"):
        paragraph = doc.add_paragraph()
        paragraph.add_run(text)
        format_para(paragraph, kind)
        move_before_ch7(paragraph._element)

    def add_table(rows):
        table = doc.add_table(rows=len(rows), cols=len(rows[0]))
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        for row_idx, row in enumerate(rows):
            for col_idx, value in enumerate(row):
                set_cell_text(table.cell(row_idx, col_idx), value, row_idx == 0)
        move_before_ch7(table._element)

    add_para("第六章　性能分析与对比实验", "chapter")
    add_para(
        "为验证本文所构建的无人机飞行视角可视化系统在重建质量与交互性能方面的有效性，"
        "本章基于图书馆无人机航拍数据集开展定量评价与对比实验。实验围绕新视角合成质量、"
        "渲染效率以及可视化效果三个方面展开，重点比较本文采用的3D高斯泼溅方法与NeRF系列"
        "代表方法Nerfacto在相同数据划分下的表现。由于传统COLMAP/MVS密集重建流程依赖CUDA"
        "版本的PatchMatch Stereo，而实验环境中的COLMAP不支持CUDA，本文将MVS结果作为传统"
        "几何方法的讨论对象，将可复现实验重点放在3DGS与Nerfacto的新视角合成对比上。"
    )

    add_para("6.1 实验数据与评价设置", "section")
    add_para(
        "实验场景为校园图书馆及其周边广场区域，原始数据由无人机环绕拍摄获得，共248张图像。"
        "为保证对比实验的一致性，本文采用训练集与测试集分离的方式进行评估，其中训练集包含"
        "218张图像，测试集包含30张图像。训练图像用于3DGS与Nerfacto模型优化，测试图像仅用于"
        "模型训练完成后的新视角合成质量评价，不参与模型参数更新。"
    )
    add_para(
        "在相机位姿估计阶段，3DGS与Nerfacto均依赖COLMAP恢复相机内外参数。需要说明的是，"
        "COLMAP在Nerfstudio数据预处理过程中会对训练图像和测试图像共同进行特征匹配与位姿求解，"
        "其目的在于获得测试视角的相机参数；在后续模型训练阶段，Nerfacto仍按照文件名前缀区分"
        "训练视角与评估视角，测试图像不参与颜色和密度场优化。因此，该流程不会造成测试图像内容泄露，"
        "符合新视角合成任务的常用评价协议。"
    )
    add_para("表6-1　实验数据划分与运行环境", "caption")
    add_table([
        ["项目", "设置", "说明"],
        ["实验场景", "校园图书馆及周边广场", "包含建筑立面、道路、植被和广场等复杂元素"],
        ["图像总数", "248张", "无人机多角度环绕拍摄"],
        ["训练集", "218张", "用于3DGS与Nerfacto模型训练"],
        ["测试集", "30张", "用于PSNR、SSIM、LPIPS等指标评价"],
        ["图像分辨率", "约1600×1200", "由原始图像降采样得到"],
        ["3DGS训练轮数", "30000轮", "采用本文第四章所述训练流程"],
        ["Nerfacto训练轮数", "30000步", "基于Nerfstudio框架训练"],
    ])
    add_para(
        "本文采用PSNR、SSIM和LPIPS作为图像质量评价指标。其中PSNR主要衡量像素级误差，"
        "数值越高表示重建图像与真实图像越接近；SSIM衡量结构相似性，越接近1说明结构保持越好；"
        "LPIPS基于深度特征衡量感知差异，数值越低表示人眼主观感知越接近真实图像。除图像质量外，"
        "本文还记录模型渲染速度，用于分析其在交互式飞行视角可视化系统中的实际适用性。"
    )

    add_para("6.2 3DGS渲染质量评估", "section")
    add_para(
        "首先对本文训练得到的3DGS模型进行测试集定量评价。实验结果如表6-2所示。在经过30000轮"
        "迭代优化后，3DGS模型在测试集上取得了23.8475 dB的PSNR、0.7755的SSIM和0.2736的LPIPS。"
        "该结果说明，模型能够较好地恢复图书馆建筑立面、屋顶结构以及周边地面纹理，在无人机稀疏"
        "视角条件下仍具有较好的新视角合成能力。"
    )
    add_para("表6-2　3DGS模型测试集渲染质量指标", "caption")
    add_table([
        ["评价指标", "实验数值", "指标含义"],
        ["PSNR/dB", "23.8475", "衡量像素级误差，数值越高越好"],
        ["SSIM", "0.7755", "衡量结构相似性，数值越接近1越好"],
        ["LPIPS", "0.2736", "衡量感知差异，数值越低越好"],
    ])
    add_para(
        "从视觉效果上看，3DGS在建筑边缘、屋顶纹理和道路区域表现较稳定，能够保持较连续的视角变化效果。"
        "部分植被边缘和弱纹理区域仍可能出现轻微模糊，这是由于无人机拍摄视角间隔较大、局部纹理重复以及"
        "训练图像覆盖不均匀造成的。总体而言，3DGS在本文场景中能够满足飞行路径播放和交互浏览对画面连续性的要求。"
    )
    add_para("【图6-1占位：3DGS测试集渲染结果示例。建议后续插入3列图像：真实图像GT、3DGS渲染结果、局部细节放大。】", "placeholder")

    add_para("6.3 与Nerfacto的对比实验", "section")
    add_para(
        "为进一步分析3DGS相对于NeRF系列方法的优势，本文选取Nerfstudio框架中的Nerfacto作为对比方法。"
        "Nerfacto是NeRF系列中较常用的工程化实现，具有较完整的数据处理、训练和评估流程，适合作为新视角合成基线。"
        "实验中，Nerfacto使用与3DGS相同的训练图像和测试图像，并训练30000步后在测试集上计算PSNR、SSIM、LPIPS和渲染速度。"
    )
    add_para("表6-3　3DGS与Nerfacto新视角合成结果对比", "caption")
    add_table([
        ["方法", "PSNR/dB↑", "SSIM↑", "LPIPS↓", "FPS↑"],
        ["3DGS", "23.85", "0.776", "0.274", "60以上（Web端实测）"],
        ["Nerfacto", "20.38", "0.553", "0.466", "0.047"],
    ])
    add_para(
        "由表6-3可知，3DGS在三项图像质量指标上均优于Nerfacto。其中，3DGS的PSNR比Nerfacto高约3.47 dB，"
        "说明其像素级重建误差更低；SSIM提升约0.222，表明其对建筑轮廓和场景结构的保持能力更强；"
        "LPIPS降低约0.192，说明3DGS渲染结果在人眼感知层面更接近真实图像。"
    )
    add_para(
        "在渲染效率方面，Nerfacto在测试集评估中的FPS仅约0.047，说明其单张图像渲染耗时较长，"
        "难以直接支持实时交互式漫游。相比之下，3DGS采用显式高斯点云与光栅化渲染方式，在WebGL可视化系统中"
        "能够实现流畅播放和视角交互。因此，对于本文关注的“无人机飞行视角内容可视化”任务，3DGS不仅在图像质量上更优，"
        "也更符合实时系统部署需求。"
    )
    add_para(
        "需要指出的是，本文并不将结论表述为3DGS在所有三维重建任务中全面优于NeRF。Nerfacto的优势在于隐式场景表示"
        "和较成熟的神经渲染框架，而3DGS的优势则集中体现在显式表示、快速渲染和交互式可视化方面。因此，在本文的无人机"
        "飞行路径展示场景中，3DGS具有更强的任务适配性。"
    )
    add_para("【图6-2占位：3DGS与Nerfacto视觉对比图。建议每行选择同一测试视角，按“真实图像GT—3DGS渲染—Nerfacto渲染”三列排列，共选2至3组典型视角。】", "placeholder")

    add_para("6.4 传统MVS方法的实验说明与对比分析", "section")
    add_para(
        "除NeRF系列方法外，传统SfM/MVS也是三维重建任务中的重要基线。本文尝试基于COLMAP流程构建MVS对比实验，"
        "主要步骤包括特征提取、特征匹配、稀疏重建、图像去畸变、PatchMatch Stereo稠密匹配以及稠密点云融合。"
        "实验中，基于训练集图像的COLMAP稀疏重建能够成功完成，并得到相机位姿和稀疏点云；但在执行PatchMatch Stereo阶段，"
        "当前实验环境中的COLMAP为非CUDA版本，无法完成GPU稠密立体匹配，因此未能稳定生成完整的MVS稠密点云或网格模型。"
    )
    add_para(
        "从方法特点上看，MVS更强调几何结构恢复，输出通常为点云或三角网格，适合进行静态几何测量和模型展示；"
        "但在无人机大范围场景中，弱纹理墙面、玻璃幕墙、天空区域和重复纹理容易导致重建空洞或噪声。相比之下，"
        "3DGS虽然不是传统意义上的三角网格模型，但其高斯点云表示能够直接服务于新视角合成，并在连续飞行视角下"
        "提供更流畅的视觉效果。因此，本文将MVS作为传统几何重建路线的补充讨论，而将可量化对比重点放在3DGS与Nerfacto之间。"
    )
    add_para("【图6-3占位：COLMAP稀疏点云或MVS尝试结果示意图。如后续成功导出MVS fused.ply，可插入MVS点云/网格截图；若未成功，可插入COLMAP稀疏点云截图并说明实验环境限制。】", "placeholder")

    add_para("6.5 可视化系统运行效果分析", "section")
    add_para(
        "在完成模型质量评价后，本文进一步从系统应用角度分析3DGS模型在飞行视角可视化系统中的运行效果。"
        "第五章所实现的WebGL系统支持自由视角浏览、飞行关键帧编辑、路径播放和时间轴控制等功能。由于3DGS模型可以"
        "直接以显式高斯点形式进行光栅化渲染，系统在路径播放过程中能够保持较高的交互响应速度。"
    )
    add_para(
        "与Nerfacto逐光线采样渲染方式相比，3DGS的优势不仅体现在单帧渲染速度上，也体现在用户交互体验上。"
        "当用户拖动时间轴、切换视角或播放预设飞行路径时，3DGS能够快速反馈当前视角画面，适合构建面向展示、"
        "教学或数字场景浏览的交互式系统。Nerfacto虽然可生成测试视角图像，但渲染速度较低，更适合作为离线新视角"
        "合成对比方法，而不适合作为本文系统的实时渲染核心。"
    )
    add_para("【图6-4占位：Web端飞行视角可视化系统运行截图。建议插入路径编辑界面、飞行播放界面和关键帧视角截图。】", "placeholder")

    add_para("6.6 本章小结", "section")
    add_para(
        "本章围绕本文构建的3DGS无人机飞行视角可视化系统开展了性能分析与对比实验。实验结果表明，"
        "在相同图书馆无人机数据集和相同训练/测试划分下，3DGS在PSNR、SSIM和LPIPS三项图像质量指标上均优于Nerfacto，"
        "说明其在建筑场景新视角合成中具有更好的细节还原能力和感知质量。同时，3DGS在Web端能够支持流畅的交互式"
        "飞行路径播放，而Nerfacto测试渲染速度较低，难以满足实时可视化需求。综合定量指标、视觉效果和系统交互体验可知，"
        "3DGS更适合本文面向无人机飞行视角内容可视化的应用目标。"
    )

    if not any("6.6" in p.text and "本章小结" in p.text for p in doc.paragraphs[:130]):
        toc_before = next(
            (p for p in doc.paragraphs[:130] if p.text.strip().startswith("第七章")),
            None,
        )
        if toc_before:
            for line in reversed([
                "6.6 本章小结\t33",
                "6.5 可视化系统运行效果分析\t33",
                "6.4 传统MVS方法的实验说明与对比分析\t33",
                "6.3 与Nerfacto的对比实验\t33",
            ]):
                p = toc_before.insert_paragraph_before(line)
                format_para(p, "body")
                p.paragraph_format.first_line_indent = Cm(0)

    doc.save(str(OUTPUT))
    print(f"saved: {OUTPUT}")


if __name__ == "__main__":
    main()
