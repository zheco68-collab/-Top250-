"""
 获取豆瓣电影 Top250，保存为 CSV，并进行数据分析图表生成
"""
import requests
from bs4 import BeautifulSoup
import csv
import pandas as pd
import json
import webbrowser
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
        
        # 提取评价人数 (新增逻辑)
        star_div = tag_li.find('div', 'star')
        if star_div:
            spans = star_div.find_all('span')
            movie['votes'] = '0'
            for span in spans:
                if '人评价' in span.text:
                    # 剥离中文，只保留纯数字字符串
                    movie['votes'] = span.text.replace('人评价', '').strip()
                    break
        else:
            movie['votes'] = '0'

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
        # 在表头字段列表中加入 'votes'
        fieldnames = ['rank', 'name', 'year', 'score', 'votes', 'desc']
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


# --- 2. 数据分析与动态大屏生成部分 ---

def generate_html_dashboard(csv_filename):
    print("开始进行数据分析并生成互动式 HTML 大屏...")
    
    # 1. 读取并清洗数据
    try:
        df = pd.read_csv(csv_filename)
    except FileNotFoundError:
        print("未找到 CSV 文件，请先执行爬虫获取数据！")
        return

    # 兼容中英文表头 (加入 '评价人数': 'votes')
    if '年份' in df.columns:
        df.rename(columns={'排名': 'rank', '电影名称': 'name', '年份': 'year', '评分': 'score', '评价人数': 'votes', '评词': 'desc'}, inplace=True)

    if 'year' not in df.columns:
        print("\n⚠️ 错误：在 CSV 文件中没有找到 'year' 列！")
        return

    # 数据清洗
    df['year'] = df['year'].astype(str).str.extract(r'(\d{4})')
    df['year'] = pd.to_numeric(df['year'], errors='coerce')
    df['score'] = pd.to_numeric(df['score'])
    df['votes'] = pd.to_numeric(df['votes'], errors='coerce').fillna(0) # 将评价人数转换为数字格式
    df = df.dropna(subset=['year'])

    # 2. 核心数据聚合计算
    # [图表1数据] 评分分布
    score_counts = df['score'].value_counts().sort_index()
    score_dist_data = {
        'scores': score_counts.index.astype(str).tolist(),
        'counts': score_counts.values.tolist()
    }

    # [图表2数据] 上榜数量最多的年份 Top15
    year_counts = df['year'].value_counts().head(15).sort_values()
    year_top_data = {
        'years': year_counts.index.astype(int).astype(str).tolist(),
        'counts': year_counts.values.tolist()
    }

    # [图表3数据] 经典电影年代分布
    bins = [1900, 1980, 1990, 2000, 2010, 2030]
    labels = ['80年代前', '80年代', '90年代', '00年代', '10年代及以后']
    df['decade'] = pd.cut(df['year'], bins=bins, labels=labels, right=False)
    decade_counts = df['decade'].value_counts()
    decade_data = [{"value": int(v), "name": str(k)} for k, v in decade_counts.items() if pd.notna(k)]

    # [图表4数据] 高产年份平均评分趋势
    year_group = df.groupby('year').agg({'score': ['mean', 'count']}).reset_index()
    year_group.columns = ['year', 'avg_score', 'count']
    valid_years = year_group[year_group['count'] >= 2].sort_values('year')
    trend_data = {
        'years': valid_years['year'].astype(int).astype(str).tolist(),
        'avgScores': valid_years['avg_score'].round(2).tolist()
    }
    
    # [图表5数据 - 新增] 评价人数最多的 Top 50 电影
    top_votes_df = df.sort_values(by='votes', ascending=False).head(50)
    votes_data = {
        'names': top_votes_df['name'].tolist(),
        'votes': top_votes_df['votes'].tolist()
    }

    # 3. 构建 HTML 模板 (包含 ECharts 和 CSS)
    html_top = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>豆瓣电影 Top250 多维数据大屏</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.5.0/dist/echarts.min.js"></script>
    <style>
        :root { --bg-color: #f4f7f6; --card-bg: #ffffff; --text-main: #2c3e50; --text-muted: #7f8c8d; --shadow: 0 8px 20px rgba(0, 0, 0, 0.05); --border-radius: 16px; }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; background-color: var(--bg-color); color: var(--text-main); padding: 24px; min-height: 100vh; }
        .dashboard-header { text-align: center; margin-bottom: 30px; padding: 20px 0; }
        .dashboard-header h1 { font-size: 32px; font-weight: 800; color: #1a252f; letter-spacing: 1px; margin-bottom: 8px; }
        .dashboard-header p { font-size: 16px; color: var(--text-muted); }
        .dashboard-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 24px; max-width: 1400px; margin: 0 auto; }
        .chart-card { background-color: var(--card-bg); border-radius: var(--border-radius); box-shadow: var(--shadow); padding: 20px; transition: transform 0.3s ease, box-shadow 0.3s ease; }
        .chart-card:hover { transform: translateY(-4px); box-shadow: 0 12px 24px rgba(0, 0, 0, 0.08); }
        .chart-container { width: 100%; height: 380px; }
        /* 新增：跨两列的宽图表容器 */
        .full-width { grid-column: 1 / -1; }
        .tall-container { height: 450px; } 
        @media (max-width: 992px) { .dashboard-grid { grid-template-columns: 1fr; } }
    </style>
</head>
<body>
    <div class="dashboard-header">
        <h1>豆瓣电影 Top250 自动化数据大屏</h1>
        <p>Generated by Python Pandas & ECharts</p>
    </div>
    <div class="dashboard-grid">
        <div class="chart-card"><div id="chart-score-dist" class="chart-container"></div></div>
        <div class="chart-card"><div id="chart-year-top" class="chart-container"></div></div>
        <div class="chart-card"><div id="chart-decade-pie" class="chart-container"></div></div>
        <div class="chart-card"><div id="chart-score-trend" class="chart-container"></div></div>
        <!-- 新增：评价人数统计图 -->
        <div class="chart-card full-width"><div id="chart-votes-bar" class="chart-container tall-container"></div></div>
    </div>
    <script>
"""

    # 使用 json.dumps 将 Python 字典安全地转换为 JavaScript 对象
    js_data = f"""
        // 这里是 Python 自动计算并注入的真实数据
        const scoreDistData = {json.dumps(score_dist_data)};
        const yearTopData = {json.dumps(year_top_data)};
        const decadeData = {json.dumps(decade_data)};
        const trendData = {json.dumps(trend_data)};
        const votesData = {json.dumps(votes_data)};
    """

    html_bottom = """
        // 初始化图表 1 (柱状图)
        const chartScoreDist = echarts.init(document.getElementById('chart-score-dist'));
        chartScoreDist.setOption({
            title: { text: '电影评分分布情况', left: 'center', textStyle: { color: '#34495E' } },
            tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
            grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
            xAxis: { type: 'category', data: scoreDistData.scores, axisLabel: { color: '#7F8C8D' }, axisLine: { lineStyle: { color: '#BDC3C7' } } },
            yAxis: { type: 'value', name: '电影数量 (部)', splitLine: { lineStyle: { type: 'dashed', color: '#E0E6ED' } } },
            series: [{
                name: '数量', type: 'bar', data: scoreDistData.counts,
                itemStyle: { borderRadius: [6, 6, 0, 0], color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#36D1DC' }, { offset: 1, color: '#5B86E5' }]) },
                label: { show: true, position: 'top', color: '#34495E', fontWeight: 'bold' }
            }]
        });

        // 初始化图表 2 (条形图)
        const chartYearTop = echarts.init(document.getElementById('chart-year-top'));
        chartYearTop.setOption({
            title: { text: '上榜数量最多的年份 Top15', left: 'center', textStyle: { color: '#34495E' } },
            tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
            grid: { left: '3%', right: '8%', bottom: '3%', containLabel: true },
            xAxis: { type: 'value', splitLine: { lineStyle: { type: 'dashed', color: '#E0E6ED' } } },
            yAxis: { type: 'category', data: yearTopData.years, axisLabel: { color: '#7F8C8D', fontWeight: 'bold' }, axisLine: { lineStyle: { color: '#BDC3C7' } } },
            series: [{
                name: '上榜数量', type: 'bar', data: yearTopData.counts,
                itemStyle: { borderRadius: [0, 6, 6, 0], color: new echarts.graphic.LinearGradient(1, 0, 0, 0, [{ offset: 0, color: '#FF8008' }, { offset: 1, color: '#FFC837' }]) },
                label: { show: true, position: 'right', color: '#34495E', fontWeight: 'bold' }
            }]
        });

        // 初始化图表 3 (环形图)
        const chartDecadePie = echarts.init(document.getElementById('chart-decade-pie'));
        chartDecadePie.setOption({
            title: { text: '经典电影年代分布', left: 'center', textStyle: { color: '#34495E' } },
            tooltip: { trigger: 'item', formatter: '{a} <br/>{b}: {c}部 ({d}%)' },
            legend: { top: 'bottom', textStyle: { color: '#7F8C8D' } },
            color: ['#FF9A9E', '#FECFEF', '#A1C4FD', '#C2E9FB', '#D4FC79'],
            series: [{
                name: '年代占比', type: 'pie', radius: ['45%', '70%'], avoidLabelOverlap: false,
                itemStyle: { borderRadius: 10, borderColor: '#fff', borderWidth: 2 },
                label: { show: true, formatter: '{b}\\n{d}%', fontWeight: 'bold', color: '#34495E' },
                labelLine: { show: true, smooth: 0.2, length: 10, length2: 20 },
                data: decadeData
            }]
        });

        // 初始化图表 4 (面积折线图)
        const chartScoreTrend = echarts.init(document.getElementById('chart-score-trend'));
        chartScoreTrend.setOption({
            title: { text: '高产年份平均评分趋势', left: 'center', textStyle: { color: '#34495E' } },
            tooltip: { trigger: 'axis' },
            grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
            xAxis: { type: 'category', boundaryGap: false, data: trendData.years, axisLine: { lineStyle: { color: '#BDC3C7' } } },
            yAxis: { type: 'value', min: 8.5, max: 9.3, splitLine: { lineStyle: { type: 'dashed', color: '#E0E6ED' } } },
            series: [{
                name: '平均评分', type: 'line', data: trendData.avgScores, smooth: true, symbolSize: 8,
                itemStyle: { color: '#8E2DE2' },
                areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(142, 45, 226, 0.4)' }, { offset: 1, color: 'rgba(74, 0, 224, 0.05)' }]) }
            }]
        });
        
        // 初始化图表 5 (评价人数统计柱状图 - 新增)
        const chartVotesBar = echarts.init(document.getElementById('chart-votes-bar'));
        chartVotesBar.setOption({
            title: { text: '评价人数统计柱状图 (Top 50)', left: 'center', textStyle: { color: '#34495E', fontSize: 20 } },
            tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
            grid: { left: '4%', right: '4%', bottom: '25%', containLabel: true }, // 增加 bottom 空间放置倾斜字体
            xAxis: { 
                type: 'category', 
                name: '电影名称',
                nameLocation: 'middle',
                nameGap: 60,
                data: votesData.names, 
                axisLabel: { 
                    color: '#2c3e50', 
                    rotate: 45, // 文字倾斜 45 度
                    interval: 0, // 强制显示所有电影名称
                    fontSize: 10
                }, 
                axisLine: { lineStyle: { color: '#BDC3C7' } } 
            },
            yAxis: { 
                type: 'value', 
                name: '评价人数 / 人', 
                splitLine: { lineStyle: { type: 'dashed', color: '#E0E6ED' } } 
            },
            series: [{
                name: '评价人数', 
                type: 'bar', 
                data: votesData.votes,
                itemStyle: { color: '#2980b9' } // 采用跟截图接近的经典蓝色
            }]
        });

        window.addEventListener('resize', () => {
            chartScoreDist.resize(); chartYearTop.resize(); chartDecadePie.resize(); chartScoreTrend.resize(); chartVotesBar.resize();
        });
    </script>
</body>
</html>
"""

    # 4. 拼装完毕，写入 HTML 文件
    final_html = html_top + js_data + html_bottom
    output_html = "douban_dashboard_auto.html"
    
    with open(output_html, "w", encoding="utf-8") as f:
        f.write(final_html)
        
    print(f"✅ 动态大屏已成功生成！文件位置：{os.path.abspath(output_html)}")
    
    # 5. 自动唤起默认浏览器打开该页面
    try:
        webbrowser.open('file://' + os.path.abspath(output_html))
    except Exception as e:
        print(f"尝试打开浏览器失败，请手动双击打开 {output_html}。错误信息：{e}")

if __name__ == "__main__":
    csv_file = "douban_top250.csv"
    
    # 执行步骤1：爬取并保存 CSV
    scrape_and_save(csv_file)
    
    # 执行步骤2：读取 CSV 并生成交互式网页
    generate_html_dashboard(csv_file)