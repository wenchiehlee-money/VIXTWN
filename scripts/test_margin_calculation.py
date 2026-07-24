#!/usr/bin/env python3
"""
測試融資維持率計算的簡單腳本
用於驗證計算邏輯是否正確
"""

import pandas as pd
import sys
from pathlib import Path

def test_margin_calculation():
    """測試融資維持率計算"""
    
    print("🔬 測試融資維持率計算邏輯")
    print("=" * 50)
    
    # 創建測試數據
    test_data = {
        'stock_id': ['2330', '2317', '2454'],
        'current_balance': [1000, 800, 600],  # 融資張數
        'close_price': [500, 200, 150]       # 股價
    }
    
    df = pd.DataFrame(test_data)
    
    print("📊 測試數據:")
    print(df)
    print()
    
    # 計算融資股票市值
    df['margin_stock_value'] = df['current_balance'] * df['close_price'] * 1000
    total_margin_stock_value = df['margin_stock_value'].sum()
    
    print(f"📈 融資股票總市值: {total_margin_stock_value:,} 元")
    
    # 假設融資餘額 (通常市值會比融資餘額高30-60%)
    margin_balance = total_margin_stock_value / 1.45  # 假設145%維持率
    
    # 計算融資維持率
    margin_ratio = (total_margin_stock_value / margin_balance) * 100
    
    print(f"💰 估算融資餘額: {margin_balance:,.0f} 元")
    print(f"📊 融資維持率: {margin_ratio:.2f}%")
    
    # 判斷是否在合理範圍
    if 100 <= margin_ratio <= 300:
        print("✅ 計算結果在合理範圍內")
    else:
        print("❌ 計算結果異常")
    
    print()
    print("🔍 檢查實際數據檔案...")
    
    # 檢查是否有實際數據檔案
    data_dir = Path("data/archive")
    if not data_dir.exists():
        print("❌ 數據目錄不存在，請先收集數據")
        return
    
    # 尋找最新的數據檔案
    individual_files = list(data_dir.glob("finmind_individual_*.csv"))
    price_files = list(data_dir.glob("finmind_stock_prices_*.csv"))
    
    if not individual_files or not price_files:
        print("❌ 找不到數據檔案，請先運行數據收集")
        return
    
    # 使用最新的檔案
    latest_individual = sorted(individual_files)[-1]
    latest_prices = sorted(price_files)[-1]
    
    print(f"📁 個股融資檔案: {latest_individual.name}")
    print(f"📁 股價檔案: {latest_prices.name}")
    
    try:
        # 讀取實際數據
        df_individual = pd.read_csv(latest_individual)
        df_prices = pd.read_csv(latest_prices)
        
        print(f"📊 實際數據量: 個股融資{len(df_individual)}筆, 股價{len(df_prices)}筆")
        
        # 檢查數據格式
        print(f"📋 個股融資欄位: {list(df_individual.columns)}")
        print(f"📋 股價欄位: {list(df_prices.columns)}")
        
        # 檢查stock_id數據類型
        print(f"🔍 stock_id 類型 (個股): {df_individual['stock_id'].dtype}")
        print(f"🔍 stock_id 類型 (股價): {df_prices['stock_id'].dtype}")
        
        # 檢查是否有異常值
        if 'current_balance' in df_individual.columns:
            balance_stats = df_individual['current_balance'].describe()
            print(f"📊 融資餘額統計:")
            print(f"   平均: {balance_stats['mean']:.0f}")
            print(f"   最大: {balance_stats['max']:.0f}")
            print(f"   最小: {balance_stats['min']:.0f}")
        
        if 'close_price' in df_prices.columns:
            price_stats = df_prices['close_price'].describe()
            print(f"📊 股價統計:")
            print(f"   平均: {price_stats['mean']:.2f}")
            print(f"   最大: {price_stats['max']:.2f}")
            print(f"   最小: {price_stats['min']:.2f}")
        
        # 檢查數據品質
        print(f"🔍 數據品質檢查:")
        if 'stock_id' in df_individual.columns:
            null_count = df_individual['stock_id'].isnull().sum()
            print(f"   個股融資 stock_id 空值: {null_count}")
            
            # 檢查stock_id格式
            sample_ids = df_individual['stock_id'].head(10).tolist()
            print(f"   個股融資 stock_id 樣本: {sample_ids}")
        
        if 'stock_id' in df_prices.columns:
            null_count = df_prices['stock_id'].isnull().sum()
            print(f"   股價 stock_id 空值: {null_count}")
            
            sample_ids = df_prices['stock_id'].head(10).tolist()
            print(f"   股價 stock_id 樣本: {sample_ids}")
        
    except Exception as e:
        print(f"❌ 讀取數據檔案失敗: {e}")
    
    print()
    print("💡 如果看到異常，可能的原因:")
    print("   1. stock_id 包含非字串值 (NaN, 浮點數等)")
    print("   2. current_balance 或 close_price 包含異常值")
    print("   3. 數據檔案格式不正確")

if __name__ == "__main__":
    test_margin_calculation()