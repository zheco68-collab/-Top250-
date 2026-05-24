import os
import requests  # 网络请求模块
from lxml import etree  # 数据解析模块
import pandas as pd  # 数据分析模块快
import json
import webbrowser
import re

# 全局变量定义
excelFileName = "豆瓣电影top250数据.xlsx"
csvFileName = "豆瓣电影top250数据.csv"

headers = {  # 请求头信息
    'User-Agent':
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36 Edg/108.0.1462.46'
}


# 功能函数，获取列表的第一个元素
def get_first_text(list):
    try:
        return list[0].strip()  # 返回第一个字符串，除去两端的空格
    except:
        return ""  # 返回空字符串


def check() -> bool:
    """
    判断当前的目录下是否存在目标文件，存在则无需重复爬取
    """
    if os.path.exists(csvFileName) and os.path.exists(excelFileName):
        print("已经存在文件:", excelFileName, "无需重复爬取，将直接使用现有数据生成图表。")
        return True
    else:
        print("未找到数据文件，开始网络爬取...")
        return False


def getMovieData():
    """
    使用爬虫爬取豆瓣电影数据
    """
    # 增加了一列 "年份"，以支持大屏图表的年代分析
    df = pd.DataFrame(columns=["序号", "标题", "链接", "导演", "年份", "评分", "评价人数", "简介"])

    # 使用列表生成式表示10个页面的地址
    urls = ['https://movie.douban.com/top250?start={}&filter='.format(str(i * 25)) for i in range(10)]
    count = 1  # 用来计数
    for url in urls:
        res = requests.get(url=url, headers=headers)  # 发起请求
        html = etree.HTML(res.text)  # 将返回的文本加工为可以解析的html
        lis = html.xpath('//*[@id="content"]/div/div[1]/ol/li')  # 获取每个电影的li元素
        # 解析数据
        for li in lis:
            title = get_first_text(li.xpath('./div/div[2]/div[1]/a/span[1]/text()'))  # 电影标题
            src = get_first_text(li.xpath('./div/div[2]/div[1]/a/@href'))  # 电影链接
            
            # 从 p 标签提取导演和年份
            info_texts = li.xpath('./div/div[2]/div[2]/p[1]/text()')
            dictor = get_first_text([info_texts[0]]) if len(info_texts) > 0 else ""  # 导演等信息
            year_info = get_first_text([info_texts[1]]) if len(info_texts) > 1 else "" # 包含年份信息的字符串
            # 清洗年份数据，去掉可能包含的国家/地区信息
            year = year_info.split('/')[0].strip() if year_info else "未知" 
            # 进一步正则提取纯数字年份
            year_match = re.search(r'(\d{4})', year)
            year = year_match.group(1) if year_match else "未知"
            
            score = get_first_text(li.xpath('./div/div[2]/div[2]/div/span[2]/text()'))  # 评分
            comment = get_first_text(li.xpath('./div/div[2]/div[2]/div/span[4]/text()'))  # 评价人数
            summary = get_first_text(li.xpath('./div/div[2]/div[2]/p[2]/span/text()'))  # 电影简介
            print(count, title, src, dictor, year, score, comment, summary)  # 输出

            df.loc[len(df.index)] = [count, title, src, dictor, year, score, comment, summary]

            count += 1

    df.to_excel(excelFileName, sheet_name="豆瓣电影top250数据", na_rep="")
    df.to_csv(csvFileName, index=False, encoding='utf-8-sig') # 加上 index=False 和中文编码
    print("文件已经生成！")


def generate_html_dashboard():
    """
    [新增] 基于爬取的数据生成交互式 HTML 大屏
    """
    print("开始进行数据分析并生成互动式 HTML 大屏...")
    try:
        df = pd.read_csv(csvFileName)
    except FileNotFoundError:
        print("未找到 CSV 文件，无法生成大屏！")
        return

    # 统一列名以适配大屏渲染逻辑
    df.rename(columns={'标题': 'name', '年份': 'year', '评分': 'score', '评价人数': 'votes'}, inplace=True)

    # 数据深度清洗
    df['year'] = pd.to_numeric(df['year'], errors='coerce')
    df['score'] = pd.to_numeric(df['score'])
    df['votes'] = df['votes'].astype(str).str.extract(r'(\d+)').astype(float).fillna(0) # 剥离 "xxx人评价" 提取纯数字
    df = df.dropna(subset=['year'])

    # 核心数据聚合计算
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
    
    # [图表5数据] 评价人数最多的 Top 50 电影
    top_votes_df = df.sort_values(by='votes', ascending=False).head(50)
    votes_data = {
        'names': top_votes_df['name'].tolist(),
        'votes': top_votes_df['votes'].tolist()
    }

    # 构建 HTML 模板 (包含 ECharts 和 CSS)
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
        <div class="chart-card full-width"><div id="chart-votes-bar" class="chart-container tall-container"></div></div>
    </div>
    <script>
"""
    js_data = f"""
        const scoreDistData = {json.dumps(score_dist_data)};
        const yearTopData = {json.dumps(year_top_data)};
        const decadeData = {json.dumps(decade_data)};
        const trendData = {json.dumps(trend_data)};
        const votesData = {json.dumps(votes_data)};
    """
    html_bottom = """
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
        
        const chartVotesBar = echarts.init(document.getElementById('chart-votes-bar'));
        chartVotesBar.setOption({
            title: { text: '评价人数统计柱状图 (Top 50)', left: 'center', textStyle: { color: '#34495E', fontSize: 20 } },
            tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
            grid: { left: '4%', right: '4%', bottom: '25%', containLabel: true },
            xAxis: { 
                type: 'category', 
                name: '电影名称',
                nameLocation: 'middle',
                nameGap: 60,
                data: votesData.names, 
                axisLabel: { 
                    color: '#2c3e50', 
                    rotate: 45, 
                    interval: 0,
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
                itemStyle: { color: '#2980b9' } 
            }]
        });

        window.addEventListener('resize', () => {
            chartScoreDist.resize(); chartYearTop.resize(); chartDecadePie.resize(); chartScoreTrend.resize(); chartVotesBar.resize();
        });
    </script>
</body>
</html>
"""

    final_html = html_top + js_data + html_bottom
    output_html = "douban_dashboard_auto.html"
    
    with open(output_html, "w", encoding="utf-8") as f:
        f.write(final_html)
        
    print(f" 动态大屏已成功生成！文件位置：{os.path.abspath(output_html)}")
    
    try:
        webbrowser.open('file://' + os.path.abspath(output_html))
    except Exception as e:
        print(f"尝试打开浏览器失败，请手动双击打开 {output_html}。错误信息：{e}")


def main():
    if not check():
        getMovieData()
    generate_html_dashboard()  # 运行新增的 HTML 动态大屏模块


if __name__ == '__main__':
    main()