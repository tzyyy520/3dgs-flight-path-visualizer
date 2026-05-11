# -*- coding: utf-8 -*-
from pathlib import Path
import shutil

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


SOURCE = Path("D:/桌面/初稿/第五章.docx")
OUTPUT = Path("D:/桌面/初稿/chapter5_revised.docx")
BACKUP = Path("D:/桌面/初稿/chapter5_backup_before_revised.docx")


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
    elif kind == "subsection":
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        fmt.first_line_indent = Cm(0)
        for run in paragraph.runs:
            set_run_font(run, "黑体", 12, True)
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

    ch5_indices = [
        i for i, paragraph in enumerate(doc.paragraphs)
        if paragraph.text.strip().startswith("第五章")
    ]
    if not ch5_indices:
        raise RuntimeError("Cannot find 第五章")
    ch5_idx = ch5_indices[-1]
    next_chapter_idx = next(
        i for i in range(ch5_idx + 1, len(doc.paragraphs))
        if doc.paragraphs[i].text.strip().startswith(("第六章", "第七章", "致　　谢", "参考文献"))
    )

    start_el = doc.paragraphs[ch5_idx]._element
    end_el = doc.paragraphs[next_chapter_idx]._element
    children = list(body)
    start = children.index(start_el)
    end = children.index(end_el)

    # Removing the whole chapter range also removes existing embedded screenshots
    # and any long raw-code blocks that belong to chapter 5.
    for element in children[start:end]:
        body.remove(element)

    def move_before_next_chapter(element):
        body.remove(element)
        body.insert(list(body).index(end_el), element)

    def add_para(text, kind="body"):
        paragraph = doc.add_paragraph()
        paragraph.add_run(text)
        format_para(paragraph, kind)
        move_before_next_chapter(paragraph._element)

    def add_table(rows):
        table = doc.add_table(rows=len(rows), cols=len(rows[0]))
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        for row_idx, row in enumerate(rows):
            for col_idx, value in enumerate(row):
                set_cell_text(table.cell(row_idx, col_idx), value, row_idx == 0)
        move_before_next_chapter(table._element)

    add_para("第五章　交互式飞行视角可视化系统", "chapter")
    add_para(
        "本章在第四章完成的3DGS场景重建结果基础上，设计并实现面向无人机飞行视角内容展示的交互式可视化系统。"
        "系统以Web端为主要运行载体，围绕模型加载、自由视角浏览、飞行关键帧采集、路径插值播放、参数调节与状态反馈"
        "等功能展开。与直接展示训练结果图像不同，本系统强调用户可通过鼠标、键盘和界面控件主动探索重建场景，"
        "从而将3DGS模型转化为可交互、可演示、可复用的飞行视角可视化工具。"
    )

    add_para("5.1 系统需求分析与总体设计", "section")
    add_para("5.1.1 系统功能需求", "subsection")
    add_para(
        "结合无人机场景浏览和毕业设计展示需求，系统需要满足以下功能目标：第一，支持加载3DGS训练得到的.ply或.splat模型，"
        "并在浏览器中完成实时渲染；第二，支持用户以无人机飞行习惯进行自由漫游，包括水平前进、后退、左右平移、上升、下降和鼠标环绕观察；"
        "第三，支持记录若干典型视角作为飞行关键帧，并允许用户对关键帧进行跳转、删除和清空；第四，支持根据关键帧自动生成平滑飞行路径，"
        "并提供播放、暂停、复位、停止、进度拖动和倍速控制；第五，系统需要实时反馈相机位置、注视点坐标和加载状态，方便用户复现实验视角与制作展示素材。"
    )
    add_para("5.1.2 技术选型与开发环境", "subsection")
    add_para(
        "系统采用React、TypeScript、Three.js与WebGL技术栈实现。其中React负责构建用户界面和状态管理，TypeScript用于约束关键数据结构，"
        "Three.js负责相机、向量和轨迹控制等三维基础能力，WebGL承担3DGS模型的实时渲染任务。该方案无需额外安装桌面端软件，用户通过浏览器即可访问，"
        "便于论文答辩展示和后续部署。"
    )
    add_para("5.1.3 系统总体架构", "subsection")
    add_para(
        "系统整体采用前端单页应用架构，按照数据层、渲染层、交互层和界面层组织。数据层负责解析3DGS模型文件并将高斯属性上传至GPU；"
        "渲染层以3DGS Viewer为核心，完成相机管理、深度排序和高斯泼溅绘制；交互层负责键鼠输入、关键帧管理和飞行路径调度；"
        "界面层提供模型加载、参数调节、关键帧列表和播放控制等可视化控件。用户操作经界面层和交互层转化为相机变换指令，"
        "再由渲染层提交至GPU完成画面更新，同时相机状态反向同步到界面层，形成完整的输入—渲染—反馈闭环。"
    )
    add_para("【图5-1占位：系统总体架构与数据流示意图。建议绘制四层结构：数据层、渲染层、交互层、界面层，并标注用户输入、相机状态反馈和GPU渲染输出。】", "placeholder")

    add_para("5.2 关键模块实现", "section")
    add_para("5.2.1 3DGS模型加载与Viewer初始化", "subsection")
    add_para(
        "模型加载模块支持本地文件和远程演示模型两种输入方式。本地加载时，用户通过文件选择器选取训练得到的.ply或.splat文件，"
        "浏览器将其转换为临时对象地址后传递给加载器；远程加载时，系统直接读取预设URL中的示例模型。为避免多次加载造成显存占用累积，"
        "每次加载新模型前系统都会释放旧Viewer及其GPU资源，然后根据模型类型和初始相机参数重新创建Viewer实例。该过程在论文中不贴原始代码，"
        "而以流程图方式概括其主要步骤，如图5-2所示。"
    )
    add_para("表5-1　3DGS模型加载与Viewer初始化算法流程", "caption")
    add_table([
        ["步骤", "操作", "说明"],
        ["1", "接收模型输入", "读取本地.ply/.splat文件或远程模型URL"],
        ["2", "识别模型格式", "根据文件扩展名确定加载方式"],
        ["3", "释放旧资源", "销毁旧Viewer、缓冲区和渲染相关对象"],
        ["4", "设置初始相机", "设定相机位置、注视点和上方向"],
        ["5", "创建Viewer实例", "传入模型路径、裁剪阈值和加载界面配置"],
        ["6", "更新界面状态", "显示加载进度、文件名和加载完成反馈"],
    ])
    add_para("【图5-2占位：3DGS模型加载与Viewer初始化流程图。建议用流程箭头表示“选择模型—格式识别—释放旧资源—初始化Viewer—加载完成反馈”。】", "placeholder")

    add_para("5.2.2 交互式相机控制", "subsection")
    add_para(
        "相机控制由鼠标轨迹球控制和键盘飞行控制两部分组成。鼠标操作用于环绕、缩放和平移视角，适合观察局部结构；键盘操作用于模拟无人机飞行，"
        "包括水平前进、后退、左右平移以及高度升降。为避免相机俯仰角影响前进方向，系统首先将相机前向量投影到水平面，再据此计算移动方向。"
        "这种方式保证无论用户当前向上或向下观察，按下前进键时相机始终沿水平面运动，更符合无人机操控习惯。"
    )
    add_para("表5-2　基于水平投影的相机移动伪代码", "caption")
    add_table([
        ["序号", "伪代码步骤"],
        ["1", "读取当前相机世界方向dir和相机位置pos"],
        ["2", "令forward = normalize((dir.x, 0, dir.z))，得到水平前向量"],
        ["3", "由forward与世界上方向计算right，得到水平右向量"],
        ["4", "根据W/S/A/D/↑/↓按键组合计算位移delta"],
        ["5", "将delta同时累加到camera.position和controls.target"],
        ["6", "更新Viewer并刷新相机坐标显示"],
    ])
    add_para("【图5-3占位：自由漫游与相机控制示意图。建议展示键盘WASD/升降键、鼠标环绕操作，以及左侧实时相机参数面板。】", "placeholder")

    add_para("5.2.3 飞行关键帧采集与编辑", "subsection")
    add_para(
        "飞行关键帧用于记录用户认为具有展示价值的相机姿态。每个关键帧包含相机位置、注视点位置和唯一编号。用户在自由漫游过程中点击记录按钮或按下快捷键K，"
        "系统即可将当前视角保存为一个关键帧，并在右侧列表中显示其编号和坐标信息。用户可以点击任意关键帧进行视角跳转，也可以删除单个关键帧或清空全部关键帧。"
        "关键帧列表与底部时间轴同步更新，使用户能够直观看到飞行路径由哪些视角组成。"
    )
    add_para("【图5-4占位：关键帧采集与编辑界面截图。建议展示右侧关键帧卡片、删除按钮、关键帧编号以及底部时间轴标记。】", "placeholder")

    add_para("5.2.4 样条插值与动画播放", "subsection")
    add_para(
        "当关键帧数量不少于两个时，系统分别对相机位置序列和注视点序列构建Catmull-Rom样条曲线。播放过程中，系统根据当前播放时间计算归一化进度，"
        "再从两条样条曲线中采样相机位置和注视点，并调用lookAt方法重建相机朝向。该方法避免了直接线性插值带来的转向突变，使飞行路径更加平滑。"
        "播放控制条提供播放、暂停、停止、复位、拖动进度和倍速切换等功能，满足快速预览和正式展示两类需求。"
    )
    add_para("表5-3　飞行路径播放算法流程", "caption")
    add_table([
        ["步骤", "操作", "说明"],
        ["1", "读取关键帧序列", "分别提取相机位置序列与注视点序列"],
        ["2", "构建样条曲线", "使用Catmull-Rom曲线生成平滑路径"],
        ["3", "计算播放进度", "由当前时间、总时长和倍速得到t∈[0,1]"],
        ["4", "采样相机参数", "分别获得当前位置和当前注视点"],
        ["5", "更新相机朝向", "调用lookAt使相机朝向目标点"],
        ["6", "刷新时间轴", "同步更新进度条、时间码和关键帧标记"],
    ])
    add_para("【图5-5占位：飞行路径动画播放与时间轴控制截图。建议展示播放按钮、时间码、进度条、倍速按钮和若干关键帧标记。】", "placeholder")

    add_para("5.2.5 用户界面与人机交互设计", "subsection")
    add_para(
        "系统界面按照“左侧主控面板—中间渲染视窗—右侧关键帧栏—底部播放控制条”的布局组织。左侧主控面板集中放置模型加载、相机参数、路径参数和控制设置；"
        "中间区域用于展示3DGS渲染画面，是用户观察场景的核心区域；右侧栏用于管理关键帧；底部控制条用于完成路径播放与进度调节。"
        "这种布局使模型加载、视角调整、路径编辑和动画播放四类操作保持清晰分区，降低了用户在演示过程中的操作负担。"
    )
    add_para(
        "用户操作反馈主要通过状态条、按钮状态、关键帧卡片和提示气泡实现。例如，模型加载过程中显示加载状态，加载完成后显示文件名；"
        "记录关键帧后右侧列表立即增加新卡片；播放过程中底部时间轴实时推进。上述反馈能够增强系统状态可见性，提升交互过程的确定感。"
    )
    add_para("表5-4　系统键盘快捷键一览", "caption")
    add_table([
        ["快捷键", "功能", "说明"],
        ["Space", "播放/暂停", "切换飞行路径动画播放状态"],
        ["K", "添加关键帧", "记录当前相机位置与注视点"],
        ["R", "回到起点", "将播放进度重置到第一个关键帧"],
        ["Esc", "停止动画", "停止播放并将进度归零"],
        ["W/S", "前进/后退", "沿水平前向或反向移动"],
        ["A/D", "左移/右移", "沿水平右向或反向平移"],
        ["↑/↓", "上升/下降", "沿高度方向移动相机"],
    ])
    add_para("【图5-6占位：系统主界面功能区截图。建议标注左侧主控面板、中间渲染视窗、右侧关键帧栏和底部播放控制条。】", "placeholder")

    add_para("5.3 实时渲染流畅度保障策略", "section")
    add_para(
        "无人机航拍场景的3DGS模型通常包含大量高斯点，若缺少渲染优化，交互帧率容易下降。本文系统从模型裁剪、排序异步化、状态管理和资源释放四个方面保证实时性。"
        "首先，在加载阶段设置透明度阈值，对贡献极低的高斯点进行裁剪，减少进入渲染队列的无效数据。其次，利用底层渲染库的异步排序能力降低主线程压力。"
        "再次，将自由漫游、动画播放和进度拖动设计为互斥状态，避免多种控制源同时修改相机参数导致抖动。最后，每次切换模型前主动释放旧Viewer资源，降低显存泄漏风险。"
    )
    add_para(
        "通过上述策略，系统在自由浏览和飞行路径播放过程中能够保持较好的交互响应速度。相比离线渲染单张图像的神经渲染方法，3DGS的显式表示更适合浏览器端实时展示，"
        "这也是本文选择其作为无人机飞行视角可视化核心技术的重要原因。"
    )

    add_para("5.4 系统功能演示", "section")
    add_para(
        "为更直观地展示系统工作量和功能完整性，本节按照实际使用流程设置多处截图位置。后续插图建议均使用系统真实运行截图，避免只用流程文字说明。"
        "截图应覆盖模型加载、自由漫游、关键帧编辑、路径播放和最终展示效果等关键环节。"
    )
    add_para("5.4.1 模型加载与首屏初始化", "subsection")
    add_para(
        "用户首先在左侧面板选择本地3DGS模型文件。加载过程中系统显示进度或状态提示，加载完成后中间渲染视窗出现图书馆三维场景，"
        "用户可以通过鼠标和键盘立即进入交互浏览状态。"
    )
    add_para("【图5-7占位：模型加载完成后的首屏截图。建议展示已加载文件名、主渲染画面和初始相机视角。】", "placeholder")
    add_para("5.4.2 自由漫游与视角调整", "subsection")
    add_para(
        "在自由漫游模式下，用户可通过鼠标拖拽改变观察方向，通过键盘控制飞行位置。左侧相机参数面板实时显示当前位置与注视点坐标，"
        "便于用户选择适合作为关键帧的视角。"
    )
    add_para("【图5-8占位：自由漫游过程截图。建议选取近景、俯视和侧向三个典型视角进行拼图展示。】", "placeholder")
    add_para("5.4.3 关键帧采集与轨迹预览", "subsection")
    add_para(
        "用户在若干典型视角处记录关键帧后，右侧关键帧列表和底部时间轴会同步显示路径结构。该功能使用户可以先设计飞行路线，再通过播放功能检查路径是否平滑。"
    )
    add_para("【图5-9占位：关键帧采集完成后的界面截图。建议展示多个关键帧卡片、时间轴标记和当前渲染视角。】", "placeholder")
    add_para("5.4.4 路径动画播放与展示输出", "subsection")
    add_para(
        "完成关键帧设置后，用户可点击播放按钮启动飞行动画。系统根据样条曲线连续更新相机位置和朝向，生成平滑的飞行视角展示效果。"
        "用户还可以通过倍速按钮和时间轴拖动快速查看不同时间点画面。"
    )
    add_para("【图5-10占位：飞行路径播放过程截图。建议展示起点、中间点和终点三个时刻的画面，并保留底部时间轴状态。】", "placeholder")

    add_para("5.5 本章小结", "section")
    add_para(
        "本章面向无人机飞行视角内容可视化需求，设计并实现了一套基于WebGL、Three.js、React和TypeScript的交互式3DGS浏览系统。"
        "系统完成了从模型加载、自由漫游、关键帧采集、样条路径生成到动画播放的完整工作流。根据论文写作规范，本章不再贴出大段原始代码，"
        "而将核心实现整理为流程图、算法步骤表和功能截图占位，使系统设计思路更加清晰，也更符合毕业论文对工程工作量展示的要求。"
    )

    # Lightly update TOC entries if extra chapter 5 subsections are not present.
    if not any("5.4.4" in p.text for p in doc.paragraphs[:120]):
        toc_before = next(
            (p for p in doc.paragraphs[:120] if p.text.strip().startswith("第六章")),
            None,
        )
        if toc_before:
            for line in reversed([
                "5.4.4 路径动画播放与展示输出\t35",
                "5.4.3 关键帧采集与轨迹预览\t35",
                "5.4.2 自由漫游与视角调整\t34",
                "5.4.1 模型加载与首屏初始化\t34",
            ]):
                p = toc_before.insert_paragraph_before(line)
                format_para(p, "body")
                p.paragraph_format.first_line_indent = Cm(0)

    doc.save(str(OUTPUT))
    print(f"saved: {OUTPUT}")


if __name__ == "__main__":
    main()
