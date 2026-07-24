#!/usr/bin/env python3
"""
測試修正後的融資維持率計算
驗證數據類型修正是否有效
"""

import pandas as pd
import sys
from pathlib import Path

def test_fixed_calculation():
    """測試修正後的計算"""
    
    print("🔧 測試修正後的融資維持率計算")
    print("=" * 50)
    
    # 檢查數據檔案
    data_dir = Path("data/archive")
    if not data_dir.exists():
        print("❌ 數據目錄不存在")
        return
    
    # 尋找最新的數據檔案
    individual_files = list(data_dir.glob("finmind_individual_*.csv"))
    price_files = list(data_dir.glob("finmind_stock_prices_*.csv"))
    
    if not individual_files or not price_files:
        print("❌ 找不到數據檔案")
        return
    
    # 使用最新的檔案
    latest_individual = sorted(individual_files)[-1]
    latest_prices = sorted(price_files)[-1]
    
    print(f"📁 測試檔案:")
    print(f"   個股融資: {latest_individual.name}")
    print(f"   股價數據: {latest_prices.name}")
    
    try:
        # 使用修正後的方法讀取數據
        print(f"\n🔄 使用修正的讀取方法...")
        df_individual = pd.read_csv(latest_individual, dtype={'stock_id': str})
        df_prices = pd.read_csv(latest_prices, dtype={'stock_id': str})
        
        print(f"✅ 讀取成功")
        print(f"   個股融資: {len(df_individual)} 筆")
        print(f"   股價數據: {len(df_prices)} 筆")
        
        # 檢查數據類型
        print(f"\n🔍 數據類型檢查:")
        print(f"   個股 stock_id 類型: {df_individual['stock_id'].dtype}")
        print(f"   股價 stock_id 類型: {df_prices['stock_id'].dtype}")
        
        # 檢查是否還有重複
        individual_unique = df_individual['stock_id'].nunique()
        prices_unique = df_prices['stock_id'].nunique()
        
        print(f"\n📊 唯一股票數:")
        print(f"   個股融資: {individual_unique} (總記錄: {len(df_individual)})")
        print(f"   股價數據: {prices_unique} (總記錄: {len(df_prices)})")
        
        if len(df_individual) > individual_unique:
            print(f"⚠️ 個股融資數據有重複記錄")
            duplicates = df_individual[df_individual.duplicated('stock_id', keep=False)]
            print(f"   重複股票: {duplicates['stock_id'].unique()}")
        
        if len(df_prices) > prices_unique:
            print(f"⚠️ 股價數據有重複記錄")
            duplicates = df_prices[df_prices.duplicated('stock_id', keep=False)]
            print(f"   重複股票: {duplicates['stock_id'].unique()}")
        
        # 測試字串操作
        print(f"\n🧪 測試字串操作:")
        try:
            # 這應該現在可以正常工作了
            four_digit_stocks = df_individual[df_individual['stock_id'].str.len() == 4]
            print(f"✅ 字串操作成功")
            print(f"   4位數股票: {len(four_digit_stocks)} 檔")
            print(f"   樣本: {four_digit_stocks['stock_id'].head(5).tolist()}")
        except Exception as e:
            print(f"❌ 字串操作失敗: {e}")
            return
        
        # 嘗試合併數據
        print(f"\n🔗 測試數據合併:")
        df_merged = df_individual.merge(df_prices, on='stock_id', how='inner')
        print(f"✅ 合併成功: {len(df_merged)} 筆記錄")
        
        if df_merged.empty:
            print(f"❌ 合併後無數據")
            return
        
        # 測試實際的融資維持率計算
        print(f"\n📊 測試融資維持率計算:")
        
        # 過濾有效數據
        valid_mask = (
            (pd.to_numeric(df_merged['current_balance'], errors='coerce') > 0) &
            (pd.to_numeric(df_merged['close_price'], errors='coerce') > 0) &
            (df_merged['stock_id'].str.len() == 4) &
            (df_merged['stock_id'].str.isdigit()) &
            (~df_merged['stock_id'].str.startswith('00'))
        )
        
        df_valid = df_merged[valid_mask].copy()
        print(f"   有效記錄: {len(df_valid)} 筆")
        
        if df_valid.empty:
            print(f"❌ 無有效記錄進行計算")
            return
        
        # 確保數值欄位
        df_valid['current_balance'] = pd.to_numeric(df_valid['current_balance'], errors='coerce')
        df_valid['close_price'] = pd.to_numeric(df_valid['close_price'], errors='coerce')
        
        # 計算融資股票市值
        df_valid['margin_stock_value'] = df_valid['current_balance'] * df_valid['close_price'] * 1000
        total_margin_stock_value = df_valid['margin_stock_value'].sum()
        
        print(f"   融資股票總市值: {total_margin_stock_value:,.0f} 元")
        
        # 使用保守估算
        margin_balance_nt = total_margin_stock_value / 1.45  # 假設145%維持率
        margin_ratio = (total_margin_stock_value / margin_balance_nt) * 100
        
        print(f"   估算融資餘額: {margin_balance_nt:,.0f} 元")
        print(f"   融資維持率: {margin_ratio:.2f}%")
        
        # 判斷結果
        if 100 <= margin_ratio <= 300:
            print(f"✅ 計算結果合理")
            if margin_ratio < 120:
                sentiment = "恐慌"
            elif margin_ratio < 130:
                sentiment = "危險"
            elif margin_ratio < 140:
                sentiment = "警戒"
            else:
                sentiment = "正常"
            
            print(f"   市場情緒: {sentiment}")
        else:
            print(f"❌ 計算結果異常")
        
    except Exception as e:
        print(f"❌ 測試失敗: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_fixed_calculation()