"""
 获取豆瓣电影 Top250，保存为 CSV，并进行数据分析图表生成
"""
import requests
from bs4 import BeautifulSoup
import csv
import pandas as pd
import matplotlib.pyplot as plt
import platform
import os

# --- 1. 爬虫与数据采集部分 ---

def get_url(root_url, start):
    return f"{root_url}?start={start}&filter="

def get_review(page_url):
    movies_list = []
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    response = requests.get(page_url, headers=headers)
    soup = BeautifulSoup(response.text, "lxml")
    soup = soup.find('ol', 'grid_view')
    
    if not soup:
        return movies_list

    for tag_li in soup.find_all('li'):
        movie = {}
        movie['rank'] = tag_li.find('em').string
        movie['name'] = tag_li.find_all('span', 'title')[0].string
        movie['score'] = tag_li.find('span', 'rating_num').string
        
        # 尝试抓取年份
        bd_p = tag_li.find('div', 'bd').find('p')
        if bd_p:
            texts = bd_p.text.strip().split('\n')
            if len(texts) >= 2:
                # 豆瓣的年份信息通常在第二行，用 '/' 分隔
                movie['year'] = texts[1].split('/')[0].strip()
            else:
                movie['year'] = '未知'
        else:
            movie['year'] = '未知'
            
        if tag_li.find('span', 'inq'):
            movie['desc'] = tag_li.find('span', 'inq').string
        else:
            movie['desc'] = '无评词'
            
        movies_list.append(movie)
    return movies_list

def scrape_and_save(csv_filename):
    root_url = "https://movie.douban.com/top250"
    start = 0
    
    print("开始爬取数据...")
    with open(csv_filename, mode='w', encoding='utf-8-sig', newline='') as f:
        fieldnames = ['rank', 'name', 'year', 'score', 'desc']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        # 修复：写入英文表头，使得 Pandas 能够通过 'year' 和 'score' 正确读取列
        writer.writeheader()

        while start < 250:
            movies_list = get_review(get_url(root_url, start))
            for movie_dict in movies_list:
                writer.writerow(movie_dict)
            start += 25
            print(f"已获取 {start} 条数据...")
            
    print(f"爬取完成！数据已保存至 {csv_filename}\n")


# --- 2. 数据分析与图表生成部分 ---

def set_chinese_font():
    """设置 matplotlib 的中文字体，防止图表中的中文显示为方块"""
    system = platform.system()
    if system == 'Windows':
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei'] # Windows系统
    elif system == 'Darwin':
        plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'PingFang SC'] # macOS系统
    else:
        plt.rcParams['font.sans-serif'] = ['WenQuanYi Micro Hei'] # Linux系统
    plt.rcParams['axes.unicode_minus'] = False # 正常显示负号

def analyze_and_plot(csv_filename):
    print("开始进行数据分析并生成多维图表...")
    
    # 1. 读取 CSV 数据
    try:
        df = pd.read_csv(csv_filename)
    except FileNotFoundError:
        print("未找到 CSV 文件，请先执行爬虫获取数据！")
        return

    # 修复：增加兼容性处理，如果读取到包含“年份”的中文字段，自动重命名为英文字段
    if '年份' in df.columns:
        df.rename(columns={'排名': 'rank', '电影名称': 'name', '年份': 'year', '评分': 'score', '评词': 'desc'}, inplace=True)

    # 检查数据中是否包含 'year' 列，防止读取了旧版 CSV 导致崩溃
    if 'year' not in df.columns:
        print("\n⚠️ 错误：在 CSV 文件中没有找到 'year' 列！")
        return

    # 清洗数据：提取年份中的纯数字（去掉可能的地区后缀），并将评分转为浮点数
    df['year'] = df['year'].astype(str).str.extract(r'(\d{4})')
    df['year'] = pd.to_numeric(df['year'], errors='coerce') # 转为数字以方便区间划分
    df['score'] = pd.to_numeric(df['score'])
    
    # 过滤掉无法转换为数字的无效年份数据
    df = df.dropna(subset=['year'])
    
    set_chinese_font()
    
    # 应用内置的绘图风格作为基底
    plt.style.use('ggplot')
    
    # 创建一个 2行2列 的画板，设置画板背景颜色和更宽敞的尺寸
    fig, axes = plt.subplots(2, 2, figsize=(20, 14), facecolor='#F4F6F9')
    # 添加全局大标题
    fig.suptitle('豆瓣电影 Top250 多维度数据分析报告', fontsize=28, fontweight='bold', color='#2C3E50', y=0.98)

    # ---------------------------------------------------------
    # 图表 1: 豆瓣Top250电影评分分布 (柱状图 - 左上)
    # ---------------------------------------------------------
    ax1 = axes[0, 0]
    score_counts = df['score'].value_counts().sort_index() 
    colors_left = plt.cm.Blues([0.4 + 0.6 * i / len(score_counts) for i in range(len(score_counts))])
    
    bars1 = ax1.bar(score_counts.index.astype(str), score_counts.values, 
                       color=colors_left, width=0.6, zorder=3, edgecolor='none')
                       
    ax1.set_title('豆瓣 Top250：电影评分分布', fontsize=18, color='#34495E', pad=15, fontweight='bold')
    ax1.set_xlabel('电影评分', fontsize=14, color='#7F8C8D', fontweight='bold')
    ax1.set_ylabel('电影数量（部）', fontsize=14, color='#7F8C8D', fontweight='bold')
    ax1.tick_params(axis='x', rotation=45, colors='#34495E', labelsize=12)
    ax1.tick_params(axis='y', colors='#34495E', labelsize=12)
    
    ax1.set_facecolor('#FFFFFF')
    ax1.grid(axis='y', linestyle='--', alpha=0.5, color='#BDC3C7', zorder=0)
    ax1.grid(axis='x', visible=False) 
    
    for spine in ax1.spines.values():
        spine.set_visible(False)
        
    for bar in bars1:
        height = bar.get_height()
        ax1.annotate(f'{height}',
                    xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 4), 
                    textcoords="offset points",
                    ha='center', va='bottom',
                    fontsize=12, color='#2C3E50', fontweight='bold')

    # ---------------------------------------------------------
    # 图表 2: 豆瓣Top250电影上榜最多的年份 Top15 (水平条形图 - 右上)
    # ---------------------------------------------------------
    ax2 = axes[0, 1]
    year_counts = df['year'].value_counts().head(15).sort_values() 
    colors_right = plt.cm.Oranges([0.8 - 0.4 * i / len(year_counts) for i in range(len(year_counts))])
    
    bars2 = ax2.barh(year_counts.index.astype(int).astype(str), year_counts.values, 
                         color=colors_right, height=0.6, zorder=3, edgecolor='none')
                         
    ax2.set_title('豆瓣 Top250：上榜数量最多的年份 Top15', fontsize=18, color='#34495E', pad=15, fontweight='bold')
    ax2.set_xlabel('电影数量（部）', fontsize=14, color='#7F8C8D', fontweight='bold')
    ax2.set_ylabel('上映年份', fontsize=14, color='#7F8C8D', fontweight='bold')
    ax2.tick_params(axis='both', colors='#34495E', labelsize=12)
    
    ax2.set_facecolor('#FFFFFF')
    ax2.grid(axis='x', linestyle='--', alpha=0.5, color='#BDC3C7', zorder=0)
    ax2.grid(axis='y', visible=False)
    
    for spine in ax2.spines.values():
        spine.set_visible(False)
    
    for bar in bars2:
        width = bar.get_width()
        ax2.text(width + 0.3, bar.get_y() + bar.get_height()/2, 
                     f'{int(width)}', 
                     va='center', fontsize=12, color='#2C3E50', fontweight='bold')

    # ---------------------------------------------------------
    # 图表 3: 电影所属年代分布占比 (甜甜圈环形图 - 左下)
    # ---------------------------------------------------------
    ax3 = axes[1, 0]
    
    # 划分年代区间
    bins = [1900, 1980, 1990, 2000, 2010, 2030]
    labels = ['80年代前', '80年代', '90年代', '00年代', '10年代及以后']
    df['decade'] = pd.cut(df['year'], bins=bins, labels=labels, right=False)
    decade_counts = df['decade'].value_counts()
    
    # 配色方案，使用柔和的色调
    pie_colors = ['#FF9999', '#66B2FF', '#99FF99', '#FFCC99', '#c2c2f0']
    
    # 绘制饼图
    wedges, texts, autotexts = ax3.pie(
        decade_counts.values, 
        labels=decade_counts.index, 
        autopct='%1.1f%%',
        startangle=140, 
        colors=pie_colors,
        pctdistance=0.85, # 调整百分比数字的位置
        textprops=dict(color="w", weight="bold", fontsize=12),
        wedgeprops=dict(width=0.4, edgecolor='w') # 设置 width 实现环形图效果
    )
    
    # 调整外部标签的样式
    for text in texts:
        text.set_color('#34495E')
        text.set_fontsize(13)
        text.set_weight('bold')

    ax3.set_title('豆瓣 Top250：经典电影年代分布', fontsize=18, color='#34495E', pad=15, fontweight='bold')
    ax3.set_facecolor('#FFFFFF')
    
    # ---------------------------------------------------------
    # 图表 4: 评分随时间变化的平滑趋势 (折线分布图 - 右下)
    # ---------------------------------------------------------
    ax4 = axes[1, 1]
    
    # 按年份分组，计算平均评分和每年上榜数量
    year_group = df.groupby('year').agg({'score': ['mean', 'count']}).reset_index()
    year_group.columns = ['year', 'avg_score', 'count']
    
    # 过滤掉数量太少的年份（比如只有1部电影的年份），避免平均分被个例带偏，使趋势更具代表性
    valid_years = year_group[year_group['count'] >= 2].sort_values('year')
    
    # 绘制平滑折线图（带有数据标记点）
    ax4.plot(valid_years['year'], valid_years['avg_score'], 
             color='#8E44AD', marker='o', markersize=6, linestyle='-', linewidth=2, zorder=3)
             
    # 填充折线图下方面积，增加视觉层次感
    ax4.fill_between(valid_years['year'], valid_years['avg_score'], 8.0, 
                     color='#8E44AD', alpha=0.1, zorder=2)

    ax4.set_title('豆瓣 Top250：高上榜率年份的平均评分趋势', fontsize=18, color='#34495E', pad=15, fontweight='bold')
    ax4.set_xlabel('上映年份 (仅统计上榜2部及以上的年份)', fontsize=14, color='#7F8C8D', fontweight='bold')
    ax4.set_ylabel('平均评分', fontsize=14, color='#7F8C8D', fontweight='bold')
    
    # 设置 y 轴范围，让波动看起来更合理
    ax4.set_ylim(8.0, 10.0) 
    ax4.tick_params(axis='both', colors='#34495E', labelsize=12)
    
    ax4.set_facecolor('#FFFFFF')
    ax4.grid(axis='both', linestyle='--', alpha=0.5, color='#BDC3C7', zorder=0)
    
    for spine in ax4.spines.values():
        spine.set_visible(False)

    # ---------------------------------------------------------
    # 调整布局与保存
    # ---------------------------------------------------------
    plt.tight_layout(rect=[0.02, 0.02, 0.98, 0.95]) # 调整外边距
    
    output_img = 'douban_analysis_charts_multidimensional.png'
    plt.savefig(output_img, dpi=300, bbox_inches='tight', facecolor=fig.get_facecolor())
    print(f"多维图表已生成并保存为精美图片：{output_img}")
    
    plt.show()

if __name__ == "__main__":
    csv_file = "douban_top250.csv"
    
    # 执行步骤1：爬取并保存 CSV
    scrape_and_save(csv_file)
    
    # 执行步骤2：读取 CSV 并生成数据图表
    analyze_and_plot(csv_file)