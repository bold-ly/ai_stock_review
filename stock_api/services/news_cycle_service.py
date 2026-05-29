from typing import Optional, List, Dict, Any

import akshare as ak

from stock_ai_system import get_news_data


def get_board() -> Optional[List[str]]:
    board_info = ak.stock_board_industry_summary_ths()
    # print(board_info.to_json(orient="records", force_ascii=False, indent=4))
    res = []
    for i in board_info.to_dict("records"):
        res.append(i.get("板块"))
    # return board_info.to_dict("records").get('板块')
    return res


def get_news_of_board() -> Optional[List[Dict[str,Any]]]:
    all_news = get_news_data.fetch_news_cls(3)+get_news_data.fetch_news_em(3)+get_news_data.fetch_news_ths(3)+get_news_data.fetch_news_sina(3)+get_news_data.fetch_news_cx(3)
    # all_news = get_news_data.fetch_news_em(3) + get_news_data.fetch_news_ths(3) + get_news_data.fetch_news_sina(3) + get_news_data.fetch_news_cx(3)

    # all_news = get_news_data.fetch_news_cx()
    # for i in all_news:
    #     print(i)
    return all_news

def classify(all_news:List[Dict[str,Any]] = None, board_info:List[str] = None) -> Optional[Dict[str, List[Dict[str, Any]]]]:
    if all_news is None:
        all_news = get_news_of_board() or []
    if board_info is None:
        board_info = get_board() or []
        
    boards = set(board_info)
    # print(boards)
    classified_news = {board: [] for board in boards}
    classified_news["未分类/其他"] = []

    for news in all_news:
        matched = False
        # 合并标题和内容进行搜索
        text_to_search = news['title'] + news['content']

        for board in boards:
            if board in text_to_search:
                classified_news[board].append(news)
                matched = True
                # 如果一篇新闻可能属于多个板块，这里不用 break；
                # 如果只想让它属于第一个匹配到的板块，可以加上 break。

        if not matched:
            classified_news["未分类/其他"].append(news)

    # 输出结果
    for board, news_list in classified_news.items():
        if news_list:
            print(f"【{board}】板块下有 {len(news_list)} 篇新闻")

    return classified_news


def get_stock_of_board(board_name: str) -> Optional[List[str]]:
    # 获取同花顺所有行业板块概览
    stocks = ak.stock_board_industry_summary_ths()
    stocks = stocks[stocks['板块'].str.contains(board_name)].to_dict("records")

    return stocks


if __name__ == '__main__':
    # print(classify(get_news_of_board(), get_board()))
    # news_of_board()
    print(get_stock_of_board('半导体'))