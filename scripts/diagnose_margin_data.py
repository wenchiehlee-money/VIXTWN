#!/usr/bin/env python3
"""
診斷融資維持率計算問題
找出為什麼總是計算出600,000%+的異常值
"""

import pandas as pd
import numpy as np
from pathlib import Path
import json

def diagnose_margin_calculation():
    """診斷融資維持率計算問題"""
    
    print("🔍 診斷融資維持率計算問題")
    print("=" * 60)
    
    # 找最新的數據檔案
    data_dir = Path("data/archive")
    
    individual_files = sorted(data_dir.glob("finmind_individual_*.csv"))
    aggregate_files = sorted(data_dir.glob("finmind_enhanced_aggregate_*.csv"))
    price_files = sorted(data_dir.glob("finmind_stock_prices_*.csv"))
    
    if not individual_files or not aggregate_files or not price_files:
        print("❌ 找不到完整的數據檔案")
        return
    
    # 使用最新檔案
    latest_date = individual_files[-1].name.split('_')[-1].replace('.csv', '')
    
    individual_file = None
    aggregate_file = None
    price_file = None
    
    for f in individual_files:
        if latest_date in f.name:
            individual_file = f
            break
    
    for f in aggregate_files:
        if latest_date in f.name:
            aggregate_file = f
            break
            
    for f in price_files:
        if latest_date in f.name:
            price_file = f
            break
    
    if not all([individual_file, aggregate_file, price_file]):
        print("❌ 找不到對應日期的完整檔案")
        return
    
    print(f"📅 分析日期: {latest_date}")
    print(f"📁 檔案:")
    print(f"   個股融資: {individual_file.name}")
    print(f"   市場總計: {aggregate_file.name}")
    print(f"   股價數據: {price_file.name}")
    
    try:
        # 讀取數據
        df_individual = pd.read_csv(individual_file, dtype={'stock_id': str})
        df_aggregate = pd.read_csv(aggregate_file)
        df_prices = pd.read_csv(price_file, dtype={'stock_id': str})
        
        print(f"\n📊 數據量:")
        print(f"   個股融資: {len(df_individual)} 筆")
        print(f"   市場總計: {len(df_aggregate)} 筆") 
        print(f"   股價數據: {len(df_prices)} 筆")
        
        # 檢查市場總計數據
        print(f"\n🔍 市場總計數據檢查:")
        print(f"📋 欄位: {list(df_aggregate.columns)}")
        
        if 'margin_outstanding_balance' in df_aggregate.columns:
            balance = df_aggregate.iloc[0]['margin_outstanding_balance']
            print(f"💰 融資餘額: {balance}")
            print(f"💰 融資餘額 (億): {balance:.2f} 億")
            print(f"💰 融資餘額 (元): {balance * 1e8:,.0f} 元")
            
            # 檢查是否合理
            if balance < 10:
                print(f"❌ 融資餘額異常低！正常應該200-400億")
            elif balance > 1000:
                print(f"❌ 融資餘額異常高！可能單位錯誤")
            else:
                print(f"✅ 融資餘額在合理範圍")
        else:
            print(f"❌ 找不到 margin_outstanding_balance 欄位")
            print(f"📋 可用欄位: {list(df_aggregate.columns)}")
        
        # 顯示市場總計原始數據
        print(f"\n📋 市場總計原始數據:")
        for i, row in df_aggregate.iterrows():
            print(f"   第{i+1}筆: {dict(row)}")
        
        # 檢查個股數據
        print(f"\n🔍 個股融資數據檢查:")
        df_individual['current_balance'] = pd.to_numeric(df_individual['current_balance'], errors='coerce')
        
        valid_individual = df_individual[df_individual['current_balance'] > 0].copy()
        print(f"📊 有融資餘額股票: {len(valid_individual)} 檔")
        
        if len(valid_individual) > 0:
            total_shares = valid_individual['current_balance'].sum()
            avg_shares = valid_individual['current_balance'].mean()
            print(f"📊 總融資張數: {total_shares:,.0f} 張")
            print(f"📊 平均每檔: {avg_shares:,.0f} 張")
            
            # 顯示前5大融資股票
            top5 = valid_individual.nlargest(5, 'current_balance')
            print(f"📊 前5大融資股票:")
            for _, row in top5.iterrows():
                print(f"   {row['stock_id']}: {row['current_balance']:,.0f} 張")
        
        # 檢查股價數據
        print(f"\n🔍 股價數據檢查:")
        df_prices['close_price'] = pd.to_numeric(df_prices['close_price'], errors='coerce')
        valid_prices = df_prices[df_prices['close_price'] > 0].copy()
        
        print(f"📊 有效股價: {len(valid_prices)} 檔")
        if len(valid_prices) > 0:
            avg_price = valid_prices['close_price'].mean()
            print(f"📊 平均股價: {avg_price:.2f} 元")
            
            # 顯示價格範圍
            print(f"📊 股價範圍: {valid_prices['close_price'].min():.2f} - {valid_prices['close_price'].max():.2f} 元")
        
        # 模擬計算
        print(f"\n🧮 模擬融資維持率計算:")
        
        # 合併數據
        merged = df_individual.merge(df_prices, on='stock_id', how='inner')
        merged['current_balance'] = pd.to_numeric(merged['current_balance'], errors='coerce')
        merged['close_price'] = pd.to_numeric(merged['close_price'], errors='coerce')
        
        valid_merged = merged[
            (merged['current_balance'] > 0) & 
            (merged['close_price'] > 0)
        ].copy()
        
        if len(valid_merged) > 0:
            # 計算融資股票市值
            valid_merged['margin_stock_value'] = valid_merged['current_balance'] * valid_merged['close_price'] * 1000
            total_stock_value = valid_merged['margin_stock_value'].sum()
            
            print(f"📈 融資股票總市值: {total_stock_value:,.0f} 元")
            print(f"📈 融資股票總市值: {total_stock_value/1e8:.2f} 億元")
            
            # 使用市場總計數據
            if 'margin_outstanding_balance' in df_aggregate.columns:
                market_balance_billions = df_aggregate.iloc[0]['margin_outstanding_balance']
                market_balance_nt = market_balance_billions * 1e8
                
                print(f"💰 市場融資餘額: {market_balance_nt:,.0f} 元")
                print(f"💰 市場融資餘額: {market_balance_billions:.2f} 億元")
                
                if market_balance_nt > 0:
                    calculated_ratio = (total_stock_value / market_balance_nt) * 100
                    print(f"📊 計算融資維持率: {calculated_ratio:.2f}%")
                    
                    if calculated_ratio > 10000:
                        print(f"❌ 比率異常高！問題可能是:")
                        print(f"   1. 市場餘額單位錯誤 (應該更大)")
                        print(f"   2. 個股市值計算錯誤")
                        print(f"   3. 數據結構理解錯誤")
                        
                        # 推算合理的市場餘額
                        reasonable_ratio = 145  # 假設合理比率
                        estimated_balance = total_stock_value / (reasonable_ratio / 100)
                        print(f"💡 推算合理融資餘額: {estimated_balance:,.0f} 元 ({estimated_balance/1e8:.1f}億)")
                    else:
                        print(f"✅ 比率在合理範圍")
            
            # 使用估算方法
            print(f"\n🔄 使用估算方法:")
            estimated_balance = total_stock_value / 1.45  # 假設145%維持率
            estimated_ratio = (total_stock_value / estimated_balance) * 100
            print(f"📊 估算融資維持率: {estimated_ratio:.2f}%")
            print(f"💰 估算融資餘額: {estimated_balance/1e8:.1f} 億元")
    
    except Exception as e:
        print(f"❌ 診斷過程發生錯誤: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    diagnose_margin_calculation()