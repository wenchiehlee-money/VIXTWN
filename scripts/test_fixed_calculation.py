#!/usr/bin/env python3
"""
測試修正後的融資維持率計算
使用正確的融資金額餘額
"""

import pandas as pd
from pathlib import Path

def test_fixed_calculation():
    """測試修正後的計算"""
    
    print("🔧 測試修正後的融資維持率計算")
    print("=" * 50)
    
    # 使用最新數據
    data_dir = Path("data/archive")
    
    individual_file = sorted(data_dir.glob("finmind_individual_*.csv"))[-1]
    aggregate_file = sorted(data_dir.glob("finmind_enhanced_aggregate_*.csv"))[-1]
    price_file = sorted(data_dir.glob("finmind_stock_prices_*.csv"))[-1]
    
    print(f"📁 測試檔案: {individual_file.name}")
    
    # 讀取數據
    df_individual = pd.read_csv(individual_file, dtype={'stock_id': str})
    df_aggregate = pd.read_csv(aggregate_file)
    df_prices = pd.read_csv(price_file, dtype={'stock_id': str})
    
    # 合併數據
    merged = df_individual.merge(df_prices, on='stock_id', how='inner')
    merged['current_balance'] = pd.to_numeric(merged['current_balance'], errors='coerce')
    merged['close_price'] = pd.to_numeric(merged['close_price'], errors='coerce')
    
    valid = merged[(merged['current_balance'] > 0) & (merged['close_price'] > 0)].copy()
    
    # 計算融資股票市值
    valid['margin_stock_value'] = valid['current_balance'] * valid['close_price'] * 1000
    total_stock_value = valid['margin_stock_value'].sum()
    
    print(f"📈 融資股票總市值: {total_stock_value:,.0f} 元 ({total_stock_value/1e8:.1f}億)")
    
    # 測試修正前的計算 (錯誤的)
    old_balance = df_aggregate.iloc[0]['margin_outstanding_balance'] * 1e8
    old_ratio = (total_stock_value / old_balance) * 100
    print(f"\n❌ 修正前計算 (使用張數餘額):")
    print(f"   融資餘額: {old_balance:,.0f} 元 ({old_balance/1e8:.2f}億)")
    print(f"   融資維持率: {old_ratio:,.2f}%")
    
    # 測試修正後的計算 (正確的)
    if 'margin_money_balance' in df_aggregate.columns:
        new_balance = df_aggregate.iloc[0]['margin_money_balance'] * 1e8
        new_ratio = (total_stock_value / new_balance) * 100
        print(f"\n✅ 修正後計算 (使用金額餘額):")
        print(f"   融資餘額: {new_balance:,.0f} 元 ({new_balance/1e8:.1f}億)")
        print(f"   融資維持率: {new_ratio:.2f}%")
        
        # 判斷合理性
        if 100 <= new_ratio <= 200:
            print(f"✅ 融資維持率在合理範圍內")
            
            if new_ratio < 120:
                sentiment = "恐慌"
                signal = "積極進場"
            elif new_ratio < 130:
                sentiment = "危險"
                signal = "分批進場"
            elif new_ratio < 140:
                sentiment = "警戒"
                signal = "關注"
            else:
                sentiment = "正常"
                signal = "觀望"
            
            print(f"😱 市場情緒: {sentiment}")
            print(f"💡 投資信號: {signal}")
        else:
            print(f"❌ 融資維持率仍然異常")
    else:
        print(f"❌ 找不到 margin_money_balance 欄位")
        print(f"📋 可用欄位: {list(df_aggregate.columns)}")
    
    print(f"\n📊 診斷結果:")
    print(f"   問題: 使用了融資'張數'餘額而非'金額'餘額")
    print(f"   解決: 改用 margin_money_balance 欄位")
    print(f"   差異: {new_balance/old_balance:.0f}倍")

if __name__ == "__main__":
    test_fixed_calculation()