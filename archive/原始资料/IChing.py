# -*- coding: utf-8 -*-
"""
易经二进制数学模型 - 方位与解卦
"""

import math
import random
import json
import os
# import matplotlib.pyplot as plt
# import matplotlib.patches as patches

# ============================================================
# 0. 中文字体自动设置
# ============================================================
def set_chinese_font():
    """设置 Matplotlib 使用系统可用中文字体，确保汉字正常渲染"""
    # import matplotlib.font_manager as fm
    font_list = [
        'Microsoft YaHei',       # Windows 首选
        'SimHei',                # Windows 黑体
        'WenQuanYi Zen Hei',     # Linux 文泉驿
        'STHeiti',               # macOS 黑体
        'Noto Sans CJK SC',      # 跨平台（需安装）
        'PingFang SC',           # macOS
        'Heiti SC',              # macOS
    ]
    # 将列表应用于 matplotlib 配置
    plt.rcParams['font.sans-serif'] = font_list
    plt.rcParams['font.family'] = 'sans-serif'
    plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题

# set_chinese_font()

# ============================================================
# 1. 核心字典（八卦）
# ============================================================
BAGUA = {
    '000': ('坤', '☷', '土', 0),    # 符号仅作为数据保留，绘图时不使用
    '001': ('震', '☳', '木', 45),
    '010': ('坎', '☵', '水', 270),
    '011': ('兑', '☱', '金', 135),
    '100': ('艮', '☶', '土', 315),
    '101': ('离', '☲', '火', 90),
    '110': ('巽', '☴', '木', 225),
    '111': ('乾', '☰', '金', 180),
}
BAGUA_NAME_TO_BIN = {v[0]: k for k, v in BAGUA.items()}
TRIGRAM_ORDER = ['坤', '震', '坎', '兑', '艮', '离', '巽', '乾']
TRIGRAM_BIN_LIST = ['000', '001', '010', '011', '100', '101', '110', '111']

# ============================================================
# 2. 卦辞与爻辞加载（外部JSON）
# ============================================================
def load_IChing_data(json_path='Iching.json'):
    """
    从JSON文件加载六十四卦卦辞和爻辞。
    JSON格式示例：
    {
        "111111": {
            "name": "乾为天",
            "judgment": "元，亨，利，贞。",
            "lines": ["初九：潜龙，勿用。", ...]
        },
        ...
    }
    """
    if not os.path.exists(json_path):
        print(f"⚠️ 未找到卦辞文件 {json_path}，将跳过卦辞显示。")
        print("   请创建该文件，格式见文档。")
        return {}
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)

# 加载数据（全局变量）
IChing_DATA = load_IChing_data()

# 生成六十四卦基础结构（不含卦辞，仅用于方图等）
HEXAGRAMS = {}
for i, upper_bin in enumerate(TRIGRAM_BIN_LIST):
    for j, lower_bin in enumerate(TRIGRAM_BIN_LIST):
        hex_bin = upper_bin + lower_bin
        upper_name = TRIGRAM_ORDER[i]
        lower_name = TRIGRAM_ORDER[j]
        hex_name = upper_name + lower_name
        if hex_bin in IChing_DATA:
            info = IChing_DATA[hex_bin]
            HEXAGRAMS[hex_bin] = (hex_name, upper_name, lower_name,
                                  info.get('judgment', ''),
                                  info.get('lines', ['']*6))
        else:
            HEXAGRAMS[hex_bin] = (hex_name, upper_name, lower_name, '', ['']*6)

# ============================================================
# 3. 数学坐标映射（方位）
# ============================================================
def get_xiantian_position(bin_str):
    if bin_str not in BAGUA:
        raise ValueError(f"未知八卦: {bin_str}")
    rad = math.radians(BAGUA[bin_str][3])
    return (math.cos(rad), math.sin(rad))

def get_houtian_position(bin_str):
    mapping = {
        '000': 225, '001': 90, '010': 0, '011': 270,
        '100': 45, '101': 180, '110': 135, '111': 315,
    }
    if bin_str not in mapping:
        raise ValueError(f"未知八卦: {bin_str}")
    rad = math.radians(mapping[bin_str])
    return (math.cos(rad), math.sin(rad))

def get_hexagram_grid_position(hex_bin):
    if len(hex_bin) != 6:
        raise ValueError("六十四卦需6位二进制")
    upper_bin, lower_bin = hex_bin[:3], hex_bin[3:]
    x = TRIGRAM_BIN_LIST.index(lower_bin)
    y = TRIGRAM_BIN_LIST.index(upper_bin)
    return (x, y)

# ============================================================
# 4. 起卦与解卦
# ============================================================
def generate_random_hexagram():
    return ''.join(random.choice('01') for _ in range(6))

def get_changing_lines(hex_bin):
    num_changes = random.randint(1, 3)
    positions = random.sample(range(6), num_changes)
    lst = list(hex_bin)
    for pos in positions:
        lst[5 - pos] = '1' if lst[5 - pos] == '0' else '0'
    return ''.join(lst), positions

def get_cuo_gua(hex_bin):
    return ''.join('1' if c == '0' else '0' for c in hex_bin)

def get_zong_gua(hex_bin):
    return hex_bin[::-1]

def interpret_hexagram(hex_bin):
    """返回卦辞和爻辞（若存在）"""
    if hex_bin not in HEXAGRAMS:
        return None, None
    _, _, _, judgment, lines = HEXAGRAMS[hex_bin]
    return judgment, lines

def display_interpretation(hex_bin, changing_positions):
    """打印解卦结果：卦辞 + 变爻对应的爻辞"""
    judgment, lines = interpret_hexagram(hex_bin)
    if judgment:
        print(f"\n【卦辞】{judgment}")
    else:
        print("\n（暂无卦辞数据）")
    if lines and lines[0]:
        print("【爻辞】")
        for pos in changing_positions:
            if pos < len(lines):
                print(f"  变爻（第{pos+1}爻）: {lines[pos]}")
            else:
                print(f"  变爻（第{pos+1}爻）: 无数据")
    else:
        print("（暂无爻辞数据）")

# ============================================================
# 5. 可视化
# ============================================================
def draw_bagua_circle(ax, title, position_func, radius=1.0):
    """绘制八卦方位圆图（标签使用纯中文卦名）"""
    ax.set_aspect('equal')
    ax.set_title(title, fontsize=14)
    # 绘制单位圆
    circle = patches.Circle((0, 0), radius, fill=False, linestyle='--', color='gray')
    ax.add_patch(circle)
    # 绘制八个卦
    for bin_str, (name, symbol, _, _) in BAGUA.items():
        x, y = position_func(bin_str)
        x *= radius
        y *= radius
        ax.plot(x, y, 'ko', markersize=8)
        # 只显示卦名（中文）
        label = name
        offset = 0.15
        ax.text(x + offset, y + offset, label, fontsize=12, ha='center', va='center')
    # 坐标轴
    ax.axhline(0, color='black', linewidth=0.5)
    ax.axvline(0, color='black', linewidth=0.5)
    ax.set_xlim(-1.5, 1.5)
    ax.set_ylim(-1.5, 1.5)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(True, linestyle=':')

def draw_fangtu(ax):
    """绘制伏羲六十四卦方图 (8x8网格)，标签使用卦名首字"""
    ax.set_aspect('equal')
    ax.set_title("伏羲六十四卦方图", fontsize=14)
    # 绘制网格线
    for i in range(9):
        ax.axhline(i-0.5, color='gray', linewidth=0.5)
        ax.axvline(i-0.5, color='gray', linewidth=0.5)
    # 填充卦名
    for hex_bin, (name, upper, lower, _, _) in HEXAGRAMS.items():
        x, y = get_hexagram_grid_position(hex_bin)
        plot_y = 7 - y
        # 仅用上下卦的首字组成标签（例如“乾坤”）
        label = f"{upper[0]}{lower[0]}"
        ax.text(x, plot_y, label, ha='center', va='center', fontsize=8)
    ax.set_xlim(-0.5, 7.5)
    ax.set_ylim(-0.5, 7.5)
    ax.set_xticks(range(8))
    ax.set_yticks(range(8))
    ax.set_xlabel("下卦序数: 坤0 震1 坎2 兑3 艮4 离5 巽6 乾7", fontsize=9)
    ax.set_ylabel("上卦序数", fontsize=9)
    ax.invert_yaxis()  # 使得乾(7,7)在右上

def draw_yuantu(ax):
    """绘制伏羲六十四卦圆图（极坐标示意），纯卦标注使用中文名"""
    ax.set_aspect('equal')
    ax.set_title("伏羲六十四卦圆图 (极坐标示意)", fontsize=14)
    # 绘制同心圆
    for r in [0.25, 0.5, 0.75, 1.0]:
        circle = patches.Circle((0, 0), r, fill=False, linestyle=':', color='gray')
        ax.add_patch(circle)
    # 填充所有卦点
    for hex_bin, (name, upper, lower, _, _) in HEXAGRAMS.items():
        x_idx, y_idx = get_hexagram_grid_position(hex_bin)
        theta = math.radians(x_idx * 45)
        r = 0.2 + (y_idx / 7) * 0.6
        plot_x = r * math.cos(theta)
        plot_y = r * math.sin(theta)
        ax.plot(plot_x, plot_y, 'bo', markersize=2)
    # 标注八个纯卦（红点）
    for i, bin_str in enumerate(TRIGRAM_BIN_LIST):
        name = TRIGRAM_ORDER[i]
        theta = math.radians(i * 45)
        r = 1.0
        plot_x = r * math.cos(theta)
        plot_y = r * math.sin(theta)
        ax.plot(plot_x, plot_y, 'ro', markersize=8)
        # 纯卦标注只写中文名
        ax.text(plot_x * 1.15, plot_y * 1.15, name, fontsize=10, ha='center')
    ax.axhline(0, color='black', linewidth=0.5)
    ax.axvline(0, color='black', linewidth=0.5)
    ax.set_xlim(-1.3, 1.3)
    ax.set_ylim(-1.3, 1.3)
    ax.set_xticks([])
    ax.set_yticks([])

# ============================================================
# 6. 主程序
# ============================================================
def main():
    print("=" * 50)
    print("易经二进制数学模型 - 方位与解卦")
    print("=" * 50)

    # 起卦
    hex_bin = generate_random_hexagram()
    upper_bin = hex_bin[:3]
    lower_bin = hex_bin[3:]
    upper_name = BAGUA[upper_bin][0]
    lower_name = BAGUA[lower_bin][0]
    print(f"\n【随机起卦】二进制: {hex_bin}({int(hex_bin, 2)})  (下→上)")
    print(f"  上卦 (外): {upper_bin} = {upper_name}")
    print(f"  下卦 (内): {lower_bin} = {lower_name}")
    print(f"  组合: {upper_name}{lower_name}")

    # 方位
    xian_x, xian_y = get_xiantian_position(upper_bin)
    print(f"  上卦先天方位: ({xian_x:.3f}, {xian_y:.3f})")
    hou_x, hou_y = get_houtian_position(upper_bin)
    print(f"  上卦后天方位: ({hou_x:.3f}, {hou_y:.3f})")

    # 方图坐标
    grid_x, grid_y = get_hexagram_grid_position(hex_bin)
    print(f"  方图坐标: (X={grid_x}, Y={grid_y})")

    # 变卦
    new_hex, changed_pos = get_changing_lines(hex_bin)
    print(f"\n【变卦】变爻位置: {changed_pos} (0为初爻)")
    new_upper = BAGUA[new_hex[:3]][0]
    new_lower = BAGUA[new_hex[3:]][0]
    print(f"  新二进制: {new_hex}({int(new_hex, 2)})-> {new_upper}{new_lower}")

    # 错卦、综卦
    cuo = get_cuo_gua(hex_bin)
    zong = get_zong_gua(hex_bin)
    print(f"  错卦: {BAGUA[cuo[:3]][0]}{BAGUA[cuo[3:]][0]}")
    print(f"  综卦: {BAGUA[zong[:3]][0]}{BAGUA[zong[3:]][0]}")

    # 卦辞解卦
    display_interpretation(hex_bin, changed_pos)
    display_interpretation(new_hex, changed_pos)

    # 可视化
    # fig, axes = plt.subplots(2, 2, figsize=(14, 12))
    # draw_bagua_circle(axes[0, 0], "先天八卦 (伏羲) 方位", get_xiantian_position)
    # draw_bagua_circle(axes[0, 1], "后天八卦 (文王) 方位", get_houtian_position)
    # draw_fangtu(axes[1, 0])
    # draw_yuantu(axes[1, 1])
    # plt.tight_layout()
    # plt.savefig("八卦方位模型图.png", dpi=300)
    # plt.show()
    # print("\n✅ 图表已保存为八卦方位模型图.png")

if __name__ == "__main__":
    main()