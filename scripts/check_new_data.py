#!/usr/bin/env python3
"""
Enhanced checker for FinMind data patterns with comprehensive data dumping
Analyzes and dumps ALL THREE data types with aggregated summaries and individual details:
1. Individual stock margin data (融資餘額)
2. Market aggregate data (市場總融資餘額)  
3. Daily margin calls data (單日平倉變化)
"""

import pandas as pd
import json
import os
from pathlib import Path
from datetime import datetime

def check_finmind_data_patterns():
    """Check FinMind data and create comprehensive data dumps."""
    
    print("🔍 COMPREHENSIVE FINMIND DATA ANALYSIS & DUMPING")
    print("="*80)
    
    data_dir = Path("data/archive")
    output_dir = Path("data/analysis_output")
    output_dir.mkdir(exist_ok=True)
    
    # Check for all three types of FinMind files
    individual_files = sorted(data_dir.glob("finmind_individual_*.csv"))
    aggregate_files = sorted(data_dir.glob("finmind_aggregate_*.csv"))
    margin_calls_files = sorted(data_dir.glob("finmind_margin_calls_*.csv"))
    
    print(f"📄 Individual stock files found: {len(individual_files)}")
    print(f"📊 Market aggregate files found: {len(aggregate_files)}")
    print(f"🚨 Margin calls files found: {len(margin_calls_files)}")
    
    if not individual_files and not aggregate_files and not margin_calls_files:
        print("❌ No FinMind files found!")
        print("💡 Make sure you've run: python scripts/historical_fetcher.py")
        return
    
    # ==========================================
    # PART 1: INDIVIDUAL STOCK MARGIN DATA DUMP
    # ==========================================
    print(f"\n" + "="*80)
    print("📊 PART 1: INDIVIDUAL STOCK MARGIN DATA (融資餘額) DUMP")
    print("="*80)
    
    individual_summary = []
    all_individual_data = []
    
    if individual_files:
        for file in individual_files:
            date = file.stem.split('_')[-1]
            try:
                df = pd.read_csv(file)
                
                # Add to combined dataset
                df['date'] = date
                all_individual_data.append(df)
                
                # Calculate daily summary
                daily_summary = {
                    'date': date,
                    'total_stocks': len(df),
                    'total_margin_buy': df['margin_buy'].sum() if 'margin_buy' in df.columns else 0,
                    'total_margin_sell': df['margin_sell'].sum() if 'margin_sell' in df.columns else 0,
                    'total_current_balance': df['current_balance'].sum() if 'current_balance' in df.columns else 0,
                    'avg_margin_buy': df['margin_buy'].mean() if 'margin_buy' in df.columns else 0,
                    'top_stock_by_balance': df.loc[df['current_balance'].idxmax(), 'stock_id'] if 'current_balance' in df.columns and len(df) > 0 else 'N/A',
                    'top_balance_amount': df['current_balance'].max() if 'current_balance' in df.columns else 0,
                    'stocks_with_activity': len(df[df['margin_buy'] > 0]) if 'margin_buy' in df.columns else 0
                }
                individual_summary.append(daily_summary)
                
                print(f"📈 {date}: {len(df)} stocks, Buy={daily_summary['total_margin_buy']:,.0f}, Balance={daily_summary['total_current_balance']:,.0f}")
                
            except Exception as e:
                print(f"❌ Error loading {file}: {e}")
        
        # Create comprehensive individual data dump
        if individual_summary:
            individual_df = pd.DataFrame(individual_summary)
            individual_output = output_dir / "individual_stock_summary.csv"
            individual_df.to_csv(individual_output, index=False)
            print(f"\n💾 Individual stock summary saved: {individual_output}")
            
            # Show aggregated statistics
            print(f"\n📊 INDIVIDUAL STOCK AGGREGATED STATISTICS:")
            print(f"   Total trading days: {len(individual_df)}")
            print(f"   Average daily buy volume: {individual_df['total_margin_buy'].mean():,.0f}")
            print(f"   Average daily sell volume: {individual_df['total_margin_sell'].mean():,.0f}")
            print(f"   Average outstanding balance: {individual_df['total_current_balance'].mean():,.0f}")
            print(f"   Peak balance day: {individual_df.loc[individual_df['total_current_balance'].idxmax(), 'date']}")
            print(f"   Peak balance amount: {individual_df['total_current_balance'].max():,.0f}")
        
        # Save combined individual data
        if all_individual_data:
            combined_individual = pd.concat(all_individual_data, ignore_index=True)
            combined_output = output_dir / "all_individual_stocks.csv"
            combined_individual.to_csv(combined_output, index=False)
            print(f"💾 All individual stock data saved: {combined_output}")
            
            # Top stocks analysis
            stock_totals = combined_individual.groupby('stock_id').agg({
                'current_balance': 'mean',
                'margin_buy': 'sum',
                'margin_sell': 'sum'
            }).round(0)
            stock_totals = stock_totals.sort_values('current_balance', ascending=False).head(10)
            
            print(f"\n🏆 TOP 10 STOCKS BY AVERAGE BALANCE:")
            for stock_id, row in stock_totals.iterrows():
                print(f"   {stock_id}: Balance={row['current_balance']:,.0f}, Total Buy={row['margin_buy']:,.0f}")
    
    # ==========================================
    # PART 2: MARKET AGGREGATE DATA DUMP
    # ==========================================
    print(f"\n" + "="*80)
    print("📊 PART 2: MARKET AGGREGATE DATA (市場總融資餘額) DUMP")
    print("="*80)
    
    aggregate_summary = []
    all_aggregate_data = []
    
    if aggregate_files:
        for file in aggregate_files:
            date = file.stem.split('_')[-1]
            try:
                df = pd.read_csv(file)
                
                # Add to combined dataset
                df['date'] = date
                all_aggregate_data.append(df)
                
                if len(df) > 0:
                    row = df.iloc[0]
                    
                    # Calculate daily summary
                    daily_summary = {
                        'date': date,
                        'twse_daily_buy_volume': row.get('twse_daily_buy_volume', 0),
                        'twse_daily_sell_volume': row.get('twse_daily_sell_volume', 0),
                        'twse_outstanding_balance': row.get('twse_outstanding_balance', 0),
                        'total_money_buy': row.get('total_money_buy', 0),
                        'total_money_sell': row.get('total_money_sell', 0),
                        'total_money_balance': row.get('total_money_balance', 0),
                        'net_flow': row.get('twse_daily_buy_volume', 0) - row.get('twse_daily_sell_volume', 0),
                        'utilization_rate': (row.get('twse_outstanding_balance', 0) / (row.get('twse_outstanding_balance', 0) + 1000)) * 100 if row.get('twse_outstanding_balance', 0) > 0 else 0
                    }
                    aggregate_summary.append(daily_summary)
                    
                    print(f"💰 {date}: Buy={daily_summary['twse_daily_buy_volume']:.2f}B, Sell={daily_summary['twse_daily_sell_volume']:.2f}B, Balance={daily_summary['twse_outstanding_balance']:.2f}B, Net={daily_summary['net_flow']:+.2f}B")
                
            except Exception as e:
                print(f"❌ Error loading {file}: {e}")
        
        # Create comprehensive aggregate data dump
        if aggregate_summary:
            aggregate_df = pd.DataFrame(aggregate_summary)
            aggregate_output = output_dir / "market_aggregate_summary.csv"
            aggregate_df.to_csv(aggregate_output, index=False)
            print(f"\n💾 Market aggregate summary saved: {aggregate_output}")
            
            # Show aggregated statistics
            print(f"\n📊 MARKET AGGREGATE STATISTICS:")
            print(f"   Average daily buy volume: {aggregate_df['twse_daily_buy_volume'].mean():.2f} 億元")
            print(f"   Average daily sell volume: {aggregate_df['twse_daily_sell_volume'].mean():.2f} 億元")
            print(f"   Average outstanding balance: {aggregate_df['twse_outstanding_balance'].mean():.2f} 億元")
            print(f"   Average net flow: {aggregate_df['net_flow'].mean():+.2f} 億元")
            print(f"   Peak balance: {aggregate_df['twse_outstanding_balance'].max():.2f} 億元")
            print(f"   Peak balance date: {aggregate_df.loc[aggregate_df['twse_outstanding_balance'].idxmax(), 'date']}")
            
            # Trend analysis
            if len(aggregate_df) > 1:
                first_balance = aggregate_df.iloc[0]['twse_outstanding_balance']
                last_balance = aggregate_df.iloc[-1]['twse_outstanding_balance']
                trend = ((last_balance - first_balance) / first_balance) * 100 if first_balance > 0 else 0
                print(f"   Balance trend: {trend:+.2f}% from {aggregate_df.iloc[0]['date']} to {aggregate_df.iloc[-1]['date']}")
        
        # Save combined aggregate data
        if all_aggregate_data:
            combined_aggregate = pd.concat(all_aggregate_data, ignore_index=True)
            combined_aggregate_output = output_dir / "all_market_aggregates.csv"
            combined_aggregate.to_csv(combined_aggregate_output, index=False)
            print(f"💾 All market aggregate data saved: {combined_aggregate_output}")
    
    # ==========================================
    # PART 3: MARGIN CALLS DATA DUMP
    # ==========================================
    print(f"\n" + "="*80)
    print("🚨 PART 3: DAILY MARGIN CALLS DATA (單日平倉變化) DUMP")
    print("="*80)
    
    margin_calls_summary = []
    all_margin_calls_data = []
    
    if margin_calls_files:
        for file in margin_calls_files:
            date = file.stem.split('_')[-1]
            try:
                df = pd.read_csv(file)
                
                # Add to combined dataset
                df['date'] = date
                all_margin_calls_data.append(df)
                
                # Calculate daily summary
                daily_summary = {
                    'date': date,
                    'total_stocks_with_calls': len(df),
                    'stocks_with_activity': len(df[df['total_daily_calls'] > 0]) if 'total_daily_calls' in df.columns else 0,
                    'total_margin_covering': df['margin_covering'].sum() if 'margin_covering' in df.columns else 0,
                    'total_stock_redemption': df['stock_redemption'].sum() if 'stock_redemption' in df.columns else 0,
                    'total_daily_calls': df['total_daily_calls'].sum() if 'total_daily_calls' in df.columns else 0,
                    'avg_daily_calls': df['total_daily_calls'].mean() if 'total_daily_calls' in df.columns else 0,
                    'max_single_call': df['total_daily_calls'].max() if 'total_daily_calls' in df.columns else 0,
                    'top_stock_by_calls': df.loc[df['total_daily_calls'].idxmax(), 'stock_id'] if 'total_daily_calls' in df.columns and len(df) > 0 else 'N/A',
                    'total_short_balance': df['current_short_balance'].sum() if 'current_short_balance' in df.columns else 0
                }
                margin_calls_summary.append(daily_summary)
                
                print(f"🚨 {date}: {daily_summary['stocks_with_activity']} active stocks, Total calls={daily_summary['total_daily_calls']:,.0f}, Covering={daily_summary['total_margin_covering']:,.0f}")
                
            except Exception as e:
                print(f"❌ Error loading {file}: {e}")
        
        # Create comprehensive margin calls data dump
        if margin_calls_summary:
            margin_calls_df = pd.DataFrame(margin_calls_summary)
            margin_calls_output = output_dir / "margin_calls_summary.csv"
            margin_calls_df.to_csv(margin_calls_output, index=False)
            print(f"\n💾 Margin calls summary saved: {margin_calls_output}")
            
            # Show aggregated statistics
            print(f"\n📊 MARGIN CALLS AGGREGATED STATISTICS:")
            print(f"   Average daily calls volume: {margin_calls_df['total_daily_calls'].mean():,.0f}")
            print(f"   Average stocks with activity: {margin_calls_df['stocks_with_activity'].mean():.1f}")
            print(f"   Peak calls day: {margin_calls_df.loc[margin_calls_df['total_daily_calls'].idxmax(), 'date']}")
            print(f"   Peak calls volume: {margin_calls_df['total_daily_calls'].max():,.0f}")
            print(f"   Total margin covering (period): {margin_calls_df['total_margin_covering'].sum():,.0f}")
            print(f"   Total stock redemption (period): {margin_calls_df['total_stock_redemption'].sum():,.0f}")
        
        # Save combined margin calls data
        if all_margin_calls_data:
            combined_margin_calls = pd.concat(all_margin_calls_data, ignore_index=True)
            combined_margin_calls_output = output_dir / "all_margin_calls.csv"
            combined_margin_calls.to_csv(combined_margin_calls_output, index=False)
            print(f"💾 All margin calls data saved: {combined_margin_calls_output}")
            
            # Top stocks by margin calls
            if 'total_daily_calls' in combined_margin_calls.columns:
                stock_calls = combined_margin_calls.groupby('stock_id').agg({
                    'total_daily_calls': 'sum',
                    'margin_covering': 'sum',
                    'stock_redemption': 'sum'
                }).round(0)
                stock_calls = stock_calls.sort_values('total_daily_calls', ascending=False).head(10)
                
                print(f"\n🏆 TOP 10 STOCKS BY TOTAL MARGIN CALLS:")
                for stock_id, row in stock_calls.iterrows():
                    print(f"   {stock_id}: Total={row['total_daily_calls']:,.0f}, Covering={row['margin_covering']:,.0f}")
    
    # ==========================================
    # PART 4: COMPREHENSIVE CROSS-DATA ANALYSIS
    # ==========================================
    print(f"\n" + "="*80)
    print("📈 PART 4: COMPREHENSIVE CROSS-DATA ANALYSIS & TRENDS")
    print("="*80)
    
    # Create master timeline with all data types
    master_timeline = []
    
    # Get all available dates
    all_dates = set()
    if individual_summary:
        all_dates.update([item['date'] for item in individual_summary])
    if aggregate_summary:
        all_dates.update([item['date'] for item in aggregate_summary])
    if margin_calls_summary:
        all_dates.update([item['date'] for item in margin_calls_summary])
    
    # Merge all data by date
    for date in sorted(all_dates):
        master_record = {'date': date}
        
        # Add individual stock data
        ind_data = next((item for item in individual_summary if item['date'] == date), None)
        if ind_data:
            master_record.update({
                'ind_total_stocks': ind_data['total_stocks'],
                'ind_total_buy': ind_data['total_margin_buy'],
                'ind_total_balance': ind_data['total_current_balance'],
                'ind_stocks_active': ind_data['stocks_with_activity']
            })
        
        # Add aggregate data
        agg_data = next((item for item in aggregate_summary if item['date'] == date), None)
        if agg_data:
            master_record.update({
                'agg_buy_volume': agg_data['twse_daily_buy_volume'],
                'agg_sell_volume': agg_data['twse_daily_sell_volume'],
                'agg_balance': agg_data['twse_outstanding_balance'],
                'agg_net_flow': agg_data['net_flow']
            })
        
        # Add margin calls data
        calls_data = next((item for item in margin_calls_summary if item['date'] == date), None)
        if calls_data:
            master_record.update({
                'calls_total': calls_data['total_daily_calls'],
                'calls_stocks_active': calls_data['stocks_with_activity'],
                'calls_covering': calls_data['total_margin_covering']
            })
        
        master_timeline.append(master_record)
    
    # Save master timeline
    if master_timeline:
        master_df = pd.DataFrame(master_timeline)
        master_output = output_dir / "master_timeline.csv"
        master_df.to_csv(master_output, index=False)
        print(f"💾 Master timeline saved: {master_output}")
        
        print(f"\n📊 MASTER TIMELINE OVERVIEW:")
        for record in master_timeline:
            date = record['date']
            print(f"\n  📅 {date}:")
            if 'ind_total_stocks' in record:
                print(f"    📊 Individual: {record['ind_total_stocks']} stocks, Balance={record.get('ind_total_balance', 0):,.0f}")
            if 'agg_balance' in record:
                print(f"    💰 Aggregate: Balance={record['agg_balance']:.2f}B, Net={record.get('agg_net_flow', 0):+.2f}B")
            if 'calls_total' in record:
                print(f"    🚨 Margin Calls: {record.get('calls_stocks_active', 0)} stocks, Total={record['calls_total']:,.0f}")
    
    # ==========================================
    # PART 5: DATA QUALITY & VARIATION ANALYSIS
    # ==========================================
    print(f"\n" + "="*80)
    print("✅ PART 5: DATA QUALITY & VARIATION ANALYSIS")
    print("="*80)
    
    quality_report = {
        'analysis_date': datetime.now().isoformat(),
        'files_analyzed': {
            'individual_files': len(individual_files),
            'aggregate_files': len(aggregate_files),
            'margin_calls_files': len(margin_calls_files)
        },
        'data_variation': {},
        'quality_scores': {}
    }
    
    # Check individual stock variation
    if len(individual_summary) >= 2:
        try:
            ind_variation = check_variation([item['total_current_balance'] for item in individual_summary])
            quality_report['data_variation']['individual_stocks'] = ind_variation
            print(f"✅ Individual stocks variation: {ind_variation:.1f}% coefficient of variation")
        except Exception as e:
            print(f"⚠️ Error calculating individual stocks variation: {e}")
            quality_report['data_variation']['individual_stocks'] = 'error'
    
    # Check aggregate variation
    if len(aggregate_summary) >= 2:
        try:
            agg_variation = check_variation([item['twse_outstanding_balance'] for item in aggregate_summary])
            quality_report['data_variation']['market_aggregates'] = agg_variation
            print(f"✅ Market aggregates variation: {agg_variation:.1f}% coefficient of variation")
        except Exception as e:
            print(f"⚠️ Error calculating market aggregates variation: {e}")
            quality_report['data_variation']['market_aggregates'] = 'error'
    
    # Check margin calls variation
    if len(margin_calls_summary) >= 2:
        try:
            calls_variation = check_variation([item['total_daily_calls'] for item in margin_calls_summary])
            quality_report['data_variation']['margin_calls'] = calls_variation
            print(f"✅ Margin calls variation: {calls_variation:.1f}% coefficient of variation")
        except Exception as e:
            print(f"⚠️ Error calculating margin calls variation: {e}")
            quality_report['data_variation']['margin_calls'] = 'error'
    
    # Save quality report
    quality_output = output_dir / "data_quality_report.json"
    with open(quality_output, 'w', encoding='utf-8') as f:
        json.dump(quality_report, f, indent=2, ensure_ascii=False)
    print(f"\n💾 Data quality report saved: {quality_output}")
    
    # ==========================================
    # FINAL SUMMARY
    # ==========================================
    print(f"\n" + "="*80)
    print("🎉 COMPREHENSIVE DATA DUMPING COMPLETED!")
    print("="*80)
    
    print(f"📁 Output Directory: {output_dir}")
    print(f"📊 Files Generated:")
    
    output_files = list(output_dir.glob("*.csv")) + list(output_dir.glob("*.json"))
    for file in output_files:
        file_size = file.stat().st_size / 1024  # KB
        print(f"   📄 {file.name} ({file_size:.1f} KB)")
    
    print(f"\n🎯 DATA TYPES SUCCESSFULLY DUMPED:")
    if individual_summary:
        print(f"   ✅ Individual Stock Margin Data (融資餘額): {len(individual_summary)} days")
    if aggregate_summary:
        print(f"   ✅ Market Aggregate Data (市場總融資餘額): {len(aggregate_summary)} days")
    if margin_calls_summary:
        print(f"   ✅ Daily Margin Calls Data (單日平倉變化): {len(margin_calls_summary)} days")
    
    print(f"\n💡 NEXT STEPS:")
    print(f"   1. Use CSV files for further analysis in Excel/Python")
    print(f"   2. Import master_timeline.csv for comprehensive trend analysis")
    print(f"   3. Review data_quality_report.json for validation details")
    print(f"   4. Build dashboards using the aggregated summaries")


def check_variation(values):
    """Calculate coefficient of variation to check data variation."""
    if len(values) < 2:
        return 0
    
    # Convert numpy types to native Python types to avoid compatibility issues
    import statistics
    python_values = [float(v) for v in values if v is not None]
    
    if len(python_values) < 2:
        return 0
    
    mean_val = statistics.mean(python_values)
    if mean_val == 0:
        return 0
    
    stdev_val = statistics.stdev(python_values)
    return (stdev_val / mean_val) * 100


if __name__ == "__main__":
    check_finmind_data_patterns()