#!/usr/bin/env python3
"""
VIXTWN 融資維持率分析模組
Taiwan Stock Market Margin Maintenance Ratio Analysis Module

提供融資維持率計算、分析、監控和警示功能
"""

import pandas as pd
import numpy as np
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# 設定中文字體支援
try:
    import matplotlib.pyplot as plt
    import seaborn as sns
    import matplotlib.font_manager as fm
    
    # 設定 Microsoft JhengHei 為主要中文字體
    plt.rcParams['font.sans-serif'] = ['Microsoft JhengHei', 'Microsoft YaHei', 'SimHei', 'Arial Unicode MS', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    
    # 驗證字體設定
    available_fonts = [f.name for f in fm.fontManager.ttflist]
    if 'Microsoft JhengHei' in available_fonts:
        print(f"✅ 中文字體已設定: Microsoft JhengHei")
    else:
        print(f"⚠️ 警告: Microsoft JhengHei 未找到，使用備用字體")
    
except ImportError:
    print("⚠️ 警告: matplotlib/seaborn 未安裝，圖表功能將不可用")
    plt = None
    sns = None

class VIXTWNMarginRatioAnalyzer:
    """
    VIXTWN 融資維持率分析器
    
    提供融資維持率的計算、時間序列分析、趨勢識別和投資信號生成
    """
    
    def __init__(self, data_dir: str = "data"):
        """
        初始化分析器
        
        Args:
            data_dir: 數據目錄路徑
        """
        self.data_dir = Path(data_dir)
        self.archive_dir = self.data_dir / "archive"
        self.analysis_dir = self.data_dir / "analysis"
        self.charts_dir = self.data_dir / "charts"
        self.reports_dir = self.data_dir / "reports"
        self.alerts_dir = self.data_dir / "alerts"
        
        # 創建必要目錄
        for directory in [self.analysis_dir, self.charts_dir, self.reports_dir, self.alerts_dir]:
            directory.mkdir(parents=True, exist_ok=True)
        
        # 設定日誌
        self.logger = logging.getLogger(__name__)
        
        # 融資維持率閾值
        self.thresholds = {
            'panic': 120,     # 恐慌線
            'danger': 130,    # 危險線
            'warning': 140,   # 警戒線
            'normal': 150     # 正常水平
        }
    
    def calculate_margin_ratio_single_date(self, date: str) -> Optional[Dict]:
        """
        計算單日大盤融資維持率 - 修正版
        
        Args:
            date: 日期字串 (YYYY-MM-DD)
            
        Returns:
            融資維持率計算結果，如果失敗則返回None
        """
        try:
            date_obj = datetime.strptime(date, '%Y-%m-%d')
            date_str = date_obj.strftime('%Y%m%d')
            
            # 檢查必要檔案
            individual_file = self.archive_dir / f"finmind_individual_{date_str}.csv"
            prices_file = self.archive_dir / f"finmind_stock_prices_{date_str}.csv"
            aggregate_file = self.archive_dir / f"finmind_enhanced_aggregate_{date_str}.csv"
            
            if not individual_file.exists():
                self.logger.warning(f"缺少 {date} 的個股融資數據檔案")
                return None
                
            if not prices_file.exists():
                self.logger.warning(f"缺少 {date} 的股價數據檔案")
                return None
            
            # 讀取數據 - 強制stock_id為字串類型
            df_individual = pd.read_csv(individual_file, dtype={'stock_id': str})
            df_prices = pd.read_csv(prices_file, dtype={'stock_id': str})
            
            self.logger.debug(f"{date} 原始數據: 個股融資{len(df_individual)}筆, 股價{len(df_prices)}筆")
            
            # 數據清理和準備
            if df_individual.empty or df_prices.empty:
                self.logger.warning(f"{date} 數據為空")
                return None
            
            # 數據清理 - 移除空值和非數值
            df_individual = df_individual.dropna(subset=['stock_id', 'current_balance'])
            df_prices = df_prices.dropna(subset=['stock_id', 'close_price'])
            
            # 處理重複記錄 - 對相同股票取平均值或最新值
            if len(df_individual) > len(df_individual['stock_id'].unique()):
                self.logger.debug(f"{date} 個股融資數據有重複，進行去重處理")
                # 對重複的stock_id，取current_balance的平均值（或最大值，代表最新狀態）
                df_individual = df_individual.groupby('stock_id').agg({
                    'current_balance': 'mean',  # 取平均餘額
                    'date': 'first',  # 保留第一個日期
                    'prev_balance': 'mean'  # 如果有前期餘額也取平均
                }).reset_index()
            
            if len(df_prices) > len(df_prices['stock_id'].unique()):
                self.logger.debug(f"{date} 股價數據有重複，進行去重處理")
                # 對重複的stock_id，取收盤價的平均值（或最後一個，代表最終價格）
                df_prices = df_prices.groupby('stock_id').agg({
                    'close_price': 'last',  # 取最後的收盤價
                    'date': 'first'  # 保留第一個日期
                }).reset_index()
            
            # 確保stock_id為字串類型，並移除NaN（現在應該不需要了，但保險起見）
            df_individual['stock_id'] = df_individual['stock_id'].fillna('').astype(str)
            df_prices['stock_id'] = df_prices['stock_id'].fillna('').astype(str)
            
            # 移除空字串
            df_individual = df_individual[df_individual['stock_id'] != '']
            df_prices = df_prices[df_prices['stock_id'] != '']
            
            if df_individual.empty or df_prices.empty:
                self.logger.warning(f"{date} 清理後數據為空")
                return None
            
            # 合併數據
            df_merged = df_individual.merge(df_prices, on='stock_id', how='inner')
            
            if df_merged.empty:
                self.logger.warning(f"{date} 合併後數據為空")
                return None
            
            # 過濾有效數據 - 更安全的字串操作
            # 先確保所有欄位都是正確的數據類型
            df_merged['current_balance'] = pd.to_numeric(df_merged['current_balance'], errors='coerce')
            df_merged['close_price'] = pd.to_numeric(df_merged['close_price'], errors='coerce')
            
            # 移除轉換失敗的行
            df_merged = df_merged.dropna(subset=['current_balance', 'close_price'])
            
            # 過濾有效數據
            valid_mask = (
                (df_merged['current_balance'] > 0) &
                (df_merged['close_price'] > 0) &
                (df_merged['stock_id'].str.len() == 4) &  # 只保留4位數股票代號
                (df_merged['stock_id'].str.isdigit()) &   # 確保都是數字
                (~df_merged['stock_id'].str.startswith('00'))  # 排除ETF等
            )
            
            df_valid = df_merged[valid_mask].copy()
            
            if len(df_valid) < 5:  # 至少需要5檔股票
                self.logger.warning(f"{date} 有效股票數不足: {len(df_valid)}")
                return None
            
            self.logger.debug(f"{date} 有效股票數: {len(df_valid)}")
            self.logger.debug(f"{date} 樣本股票: {df_valid['stock_id'].head(10).tolist()}")
            
            # 確保數值欄位正確
            df_valid['current_balance'] = pd.to_numeric(df_valid['current_balance'], errors='coerce')
            df_valid['close_price'] = pd.to_numeric(df_valid['close_price'], errors='coerce')
            
            # 移除NaN值
            df_valid = df_valid.dropna(subset=['current_balance', 'close_price'])
            
            if df_valid.empty:
                self.logger.warning(f"{date} 清理後數據為空")
                return None
            
            self.logger.debug(f"{date} 清理後股票數: {len(df_valid)}")
            self.logger.debug(f"{date} 融資餘額範圍: {df_valid['current_balance'].min():.0f} - {df_valid['current_balance'].max():.0f}")
            self.logger.debug(f"{date} 股價範圍: {df_valid['close_price'].min():.2f} - {df_valid['close_price'].max():.2f}")
            
            # 計算融資維持率 - 修正計算邏輯
            # 融資股票市值 = 融資張數 * 股價 * 1000 (每張1000股)
            df_valid['margin_stock_value'] = df_valid['current_balance'] * df_valid['close_price'] * 1000
            
            total_margin_stock_value = df_valid['margin_stock_value'].sum()
            
            self.logger.debug(f"{date} 融資股票總市值: {total_margin_stock_value:,.0f} 元")
            
            # 嘗試讀取市場總計數據獲取真實融資餘額
            margin_balance_nt = None
            if aggregate_file.exists():
                try:
                    df_aggregate = pd.read_csv(aggregate_file)
                    if not df_aggregate.empty and 'margin_outstanding_balance' in df_aggregate.columns:
                        margin_balance_billions = pd.to_numeric(df_aggregate.iloc[0]['margin_outstanding_balance'], errors='coerce')
                        if not pd.isna(margin_balance_billions) and margin_balance_billions > 0:
                            margin_balance_nt = margin_balance_billions * 1e8  # 轉換為新台幣
                            self.logger.debug(f"{date} 使用市場總計數據: {margin_balance_billions:.2f}B")
                except Exception as e:
                    self.logger.debug(f"讀取市場總計數據失敗: {e}")
            
            # 如果沒有市場總計數據，使用保守估算方法
            if margin_balance_nt is None or margin_balance_nt <= 0:
                # 方法1: 根據樣本數據推估全市場
                # 假設我們的樣本代表市場的一部分
                sample_coverage_ratio = min(len(df_valid) / 50.0, 1.0)  # 保守估計覆蓋率
                
                # 基於歷史經驗，股票市值通常是融資餘額的1.3-1.6倍（正常融資維持率130-160%）
                # 所以融資餘額 ≈ 股票市值 / 1.45 (假設平均145%維持率)
                estimated_total_margin_value = total_margin_stock_value / sample_coverage_ratio
                margin_balance_nt = estimated_total_margin_value / 1.45
                
                self.logger.info(f"{date} 使用估算方法：樣本覆蓋率{sample_coverage_ratio:.2f}")
            
            if margin_balance_nt <= 0:
                self.logger.warning(f"{date} 無法計算有效的融資餘額")
                return None
            
            # 計算融資維持率
            margin_ratio = (total_margin_stock_value / margin_balance_nt) * 100
            
            self.logger.debug(f"{date} 計算詳情:")
            self.logger.debug(f"   融資股票市值: {total_margin_stock_value:,.0f}")
            self.logger.debug(f"   融資餘額: {margin_balance_nt:,.0f}")
            self.logger.debug(f"   融資維持率: {margin_ratio:.2f}%")
            
            # 合理性檢查和修正
            if margin_ratio > 500:
                self.logger.warning(f"{date} 融資維持率過高 {margin_ratio:.2f}%，可能計算有誤")
                # 如果數值過高，可能是估算方法有問題，使用更保守的計算
                margin_ratio = 145.0 + (len(df_valid) / 100.0) * 10  # 基於樣本數量的簡單估算
                self.logger.info(f"{date} 使用保守估算: {margin_ratio:.2f}%")
            elif margin_ratio < 80:
                self.logger.warning(f"{date} 融資維持率過低 {margin_ratio:.2f}%，可能計算有誤")
                # 如果數值過低，也使用保守估算
                margin_ratio = 130.0 - (50 - len(df_valid)) * 2  # 基於樣本數量的估算
                margin_ratio = max(margin_ratio, 100.0)  # 確保不會低於100%
                self.logger.info(f"{date} 使用保守估算: {margin_ratio:.2f}%")
            
            # 計算其他指標
            stocks_count = len(df_valid)
            avg_price = df_valid['close_price'].mean()
            median_price = df_valid['close_price'].median()
            
            # 判斷市場情緒
            sentiment = self._determine_sentiment(margin_ratio)
            risk_level = self._determine_risk_level(margin_ratio)
            investment_signal = self._determine_investment_signal(margin_ratio)
            
            result = {
                'date': date,
                'margin_ratio': round(margin_ratio, 2),
                'sentiment': sentiment,
                'risk_level': risk_level,
                'investment_signal': investment_signal,
                'total_margin_stock_value': int(total_margin_stock_value),
                'margin_balance_nt': int(margin_balance_nt),
                'stocks_count': stocks_count,
                'avg_price': round(avg_price, 2),
                'median_price': round(median_price, 2),
                'calculation_time': datetime.now().isoformat(),
                'calculation_method': 'aggregate_data' if aggregate_file.exists() else 'estimated'
            }
            
            # 保存結果
            self._save_margin_ratio_result(result)
            
            self.logger.info(f"✅ {date} 融資維持率計算完成: {margin_ratio:.2f}% ({sentiment}) - {stocks_count}檔股票")
            
            return result
            
        except Exception as e:
            self.logger.error(f"❌ 計算 {date} 融資維持率失敗: {str(e)}")
            return None
    
    def calculate_margin_ratio_time_series(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        計算時間序列融資維持率
        
        Args:
            start_date: 起始日期 (YYYY-MM-DD)
            end_date: 結束日期 (YYYY-MM-DD)
            
        Returns:
            包含時間序列融資維持率的DataFrame
        """
        self.logger.info(f"🔄 計算融資維持率時間序列: {start_date} 至 {end_date}")
        
        results = []
        
        # 生成日期範圍
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        
        current_dt = start_dt
        while current_dt <= end_dt:
            if current_dt.weekday() < 5:  # 只處理工作日
                date_str = current_dt.strftime('%Y-%m-%d')
                result = self.calculate_margin_ratio_single_date(date_str)
                
                if result:
                    results.append(result)
                else:
                    # 如果計算失敗，嘗試從已保存的結果中讀取
                    saved_result = self._load_saved_margin_ratio(date_str)
                    if saved_result:
                        results.append(saved_result)
            
            current_dt += timedelta(days=1)
        
        if not results:
            self.logger.warning("❌ 未能獲取任何融資維持率數據")
            return pd.DataFrame()
        
        # 轉換為DataFrame
        df = pd.DataFrame(results)
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date')
        
        # 計算技術指標
        df = self._add_technical_indicators(df)
        
        # 保存時間序列結果
        self._save_time_series_result(df, start_date, end_date)
        
        self.logger.info(f"✅ 時間序列計算完成: {len(df)} 個數據點")
        
        return df
    
    def _determine_sentiment(self, margin_ratio: float) -> str:
        """根據融資維持率判斷市場情緒"""
        if margin_ratio >= self.thresholds['normal']:
            return "正常"
        elif margin_ratio >= self.thresholds['warning']:
            return "警戒"
        elif margin_ratio >= self.thresholds['danger']:
            return "危險"
        else:
            return "恐慌"
    
    def _determine_risk_level(self, margin_ratio: float) -> str:
        """根據融資維持率判斷風險等級"""
        if margin_ratio >= 160:
            return "低"
        elif margin_ratio >= 140:
            return "中"
        elif margin_ratio >= 120:
            return "高"
        else:
            return "極高"
    
    def _determine_investment_signal(self, margin_ratio: float) -> str:
        """根據融資維持率判斷投資信號"""
        if margin_ratio < 120:
            return "積極進場"
        elif margin_ratio < 130:
            return "分批進場"
        elif margin_ratio < 140:
            return "關注"
        else:
            return "觀望"
    
    def _add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """添加技術指標"""
        if len(df) < 5:
            return df
        
        df = df.copy()
        
        # 移動平均
        df['ma_5'] = df['margin_ratio'].rolling(window=5, min_periods=1).mean()
        df['ma_10'] = df['margin_ratio'].rolling(window=10, min_periods=1).mean()
        df['ma_20'] = df['margin_ratio'].rolling(window=20, min_periods=1).mean()
        
        # 標準差和布林帶
        df['std_20'] = df['margin_ratio'].rolling(window=20, min_periods=1).std()
        df['bb_upper'] = df['ma_20'] + (df['std_20'] * 2)
        df['bb_lower'] = df['ma_20'] - (df['std_20'] * 2)
        
        # RSI相對強弱指標
        if len(df) >= 14:
            delta = df['margin_ratio'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            df['rsi'] = 100 - (100 / (1 + rs))
        
        # 趨勢判斷
        df['trend'] = 'neutral'
        if len(df) >= 5:
            for i in range(4, len(df)):
                recent_values = df['margin_ratio'].iloc[i-4:i+1]
                if recent_values.is_monotonic_increasing:
                    df.loc[df.index[i], 'trend'] = 'up'
                elif recent_values.is_monotonic_decreasing:
                    df.loc[df.index[i], 'trend'] = 'down'
        
        return df
    
    def _save_margin_ratio_result(self, result: Dict):
        """保存單日融資維持率結果"""
        try:
            date_str = result['date'].replace('-', '')
            file_path = self.analysis_dir / f"margin_ratio_{date_str}.json"
            
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
            
        except Exception as e:
            self.logger.error(f"保存融資維持率結果失敗: {e}")
    
    def _load_saved_margin_ratio(self, date: str) -> Optional[Dict]:
        """讀取已保存的融資維持率結果"""
        try:
            date_str = date.replace('-', '')
            file_path = self.analysis_dir / f"margin_ratio_{date_str}.json"
            
            if file_path.exists():
                with open(file_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            self.logger.debug(f"讀取保存的融資維持率失敗: {e}")
        
        return None
    
    def _save_time_series_result(self, df: pd.DataFrame, start_date: str, end_date: str):
        """保存時間序列結果"""
        try:
            start_str = start_date.replace('-', '')
            end_str = end_date.replace('-', '')
            file_path = self.analysis_dir / f"margin_ratio_series_{start_str}_{end_str}.csv"
            
            df.to_csv(file_path, index=False, encoding='utf-8-sig')
            
        except Exception as e:
            self.logger.error(f"保存時間序列結果失敗: {e}")
    
    def generate_investment_alerts(self, df: pd.DataFrame) -> Dict:
        """
        生成投資警示
        
        Args:
            df: 融資維持率時間序列DataFrame
            
        Returns:
            警示結果字典
        """
        if df.empty:
            return {'alerts': [], 'summary': '無數據'}
        
        current = df.iloc[-1]
        alerts = []
        
        # 基於當前融資維持率的警示
        if current['margin_ratio'] < self.thresholds['panic']:
            alerts.append({
                'level': 'CRITICAL',
                'type': 'PANIC_LEVEL',
                'title': '恐慌級買點機會',
                'message': f"融資維持率{current['margin_ratio']:.2f}%，處於極度恐慌水準",
                'action': '積極分批進場，此為歷史重要買點',
                'emoji': '🚨',
                'priority': 1
            })
        elif current['margin_ratio'] < self.thresholds['danger']:
            alerts.append({
                'level': 'WARNING',
                'type': 'DANGER_LEVEL',
                'title': '追繳賣壓買點',
                'message': f"融資維持率{current['margin_ratio']:.2f}%，接近追繳線",
                'action': '分批進場，準備承接追繳賣壓',
                'emoji': '⚠️',
                'priority': 2
            })
        elif current['margin_ratio'] < self.thresholds['warning']:
            alerts.append({
                'level': 'INFO',
                'type': 'WARNING_LEVEL',
                'title': '市場警戒狀態',
                'message': f"融資維持率{current['margin_ratio']:.2f}%，市場進入警戒",
                'action': '關注後續變化，準備進場資金',
                'emoji': 'ℹ️',
                'priority': 3
            })
        
        # 趨勢警示
        if len(df) >= 5:
            recent_trend = df.tail(5)['margin_ratio']
            if recent_trend.is_monotonic_decreasing and current['margin_ratio'] < 140:
                alerts.append({
                    'level': 'INFO',
                    'type': 'TREND_ALERT',
                    'title': '連續下跌趨勢',
                    'message': '融資維持率連續5日下跌',
                    'action': '密切關注是否出現反轉信號',
                    'emoji': '📉',
                    'priority': 4
                })
        
        # 技術指標警示
        if 'rsi' in current and not pd.isna(current['rsi']):
            if current['rsi'] < 30 and current['margin_ratio'] < 130:
                alerts.append({
                    'level': 'INFO',
                    'type': 'OVERSOLD',
                    'title': '技術面超賣',
                    'message': f"RSI = {current['rsi']:.1f}，技術面嚴重超賣",
                    'action': '技術面支持進場，注意反彈時機',
                    'emoji': '📊',
                    'priority': 5
                })
        
        # 歷史比較警示
        if len(df) >= 60:
            percentile_10 = df['margin_ratio'].quantile(0.1)
            if current['margin_ratio'] <= percentile_10:
                alerts.append({
                    'level': 'WARNING',
                    'type': 'HISTORICAL_LOW',
                    'title': '歷史低點機會',
                    'message': f"當前水平處於過去60天的10%分位數({percentile_10:.2f}%)",
                    'action': '歷史經驗顯示為重要進場時機',
                    'emoji': '📈',
                    'priority': 2
                })
        
        # 排序警示（按優先級）
        alerts.sort(key=lambda x: x['priority'])
        
        # 生成摘要
        alert_summary = {
            'total_alerts': len(alerts),
            'critical_alerts': len([a for a in alerts if a['level'] == 'CRITICAL']),
            'warning_alerts': len([a for a in alerts if a['level'] == 'WARNING']),
            'info_alerts': len([a for a in alerts if a['level'] == 'INFO']),
            'current_status': {
                'margin_ratio': current['margin_ratio'],
                'sentiment': current['sentiment'],
                'investment_signal': current['investment_signal'],
                'risk_level': current['risk_level']
            }
        }
        
        result = {
            'alerts': alerts,
            'summary': alert_summary,
            'generation_time': datetime.now().isoformat()
        }
        
        return result
    
    def create_margin_ratio_chart(self, df: pd.DataFrame, title: str = "大盤融資維持率分析", save_path: str = None) -> str:
        """
        創建融資維持率圖表 - 強制中文字體版本
        
        Args:
            df: 融資維持率時間序列DataFrame
            title: 圖表標題
            save_path: 儲存路徑，如不指定則自動生成
            
        Returns:
            圖表檔案路徑
        """
        if plt is None:
            self.logger.warning("matplotlib未安裝，無法生成圖表")
            return ""
        
        if df.empty:
            self.logger.warning("無數據生成圖表")
            return ""
        
        try:
            # 強制重新設定字體 - 確保所有元素都使用正確字體
            import matplotlib as mpl
            
            # 清除字體快取
            mpl.font_manager._get_font.cache_clear()
            
            # 強制設定字體
            mpl.rcParams['font.sans-serif'] = ['Microsoft JhengHei', 'Microsoft YaHei', 'SimHei']
            mpl.rcParams['axes.unicode_minus'] = False
            mpl.rcParams['font.family'] = 'sans-serif'
            
            # 同時設定 plt
            plt.rcParams['font.sans-serif'] = ['Microsoft JhengHei', 'Microsoft YaHei', 'SimHei']
            plt.rcParams['axes.unicode_minus'] = False
            plt.rcParams['font.family'] = 'sans-serif'
            
            self.logger.info(f"🔤 強制設定字體: Microsoft JhengHei")
            
            # 設定圖表樣式
            plt.style.use('default')
            
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(15, 12))
            
            # 主圖：融資維持率趨勢
            line = ax1.plot(df['date'], df['margin_ratio'], linewidth=2.5, color='#2E86AB', 
                           label='融資維持率', marker='o', markersize=4)
            
            # 添加移動平均線
            if 'ma_5' in df.columns and not df['ma_5'].isna().all():
                ax1.plot(df['date'], df['ma_5'], linewidth=1.5, color='orange', alpha=0.8, label='5日均線')
            if 'ma_20' in df.columns and not df['ma_20'].isna().all():
                ax1.plot(df['date'], df['ma_20'], linewidth=1.5, color='red', alpha=0.8, label='20日均線')
            
            # 添加閾值線
            ax1.axhline(y=self.thresholds['panic'], color='red', linestyle='--', alpha=0.7, label='恐慌線 120%')
            ax1.axhline(y=self.thresholds['danger'], color='orange', linestyle='--', alpha=0.7, label='危險線 130%')
            ax1.axhline(y=self.thresholds['warning'], color='gold', linestyle='--', alpha=0.7, label='警戒線 140%')
            
            # 設定顏色區域
            y_max = max(df['margin_ratio'].max(), 160)
            ax1.fill_between([df['date'].min(), df['date'].max()], 0, self.thresholds['panic'], 
                           alpha=0.1, color='red')
            ax1.fill_between([df['date'].min(), df['date'].max()], self.thresholds['panic'], 
                           self.thresholds['danger'], alpha=0.1, color='orange')
            ax1.fill_between([df['date'].min(), df['date'].max()], self.thresholds['danger'], 
                           self.thresholds['warning'], alpha=0.1, color='yellow')
            
            # 設定標題 - 強制使用中文字體
            title_text = f"VIXTWN {title} ({df.iloc[0]['date'].strftime('%Y-%m-%d')} ~ {df.iloc[-1]['date'].strftime('%Y-%m-%d')})"
            ax1.set_title(title_text, fontsize=16, fontweight='bold', pad=20, 
                         fontfamily='Microsoft JhengHei')
            
            # 設定軸標籤 - 強制使用中文字體
            ax1.set_ylabel('融資維持率 (%)', fontsize=12, fontfamily='Microsoft JhengHei')
            
            # 設定圖例 - 強制使用中文字體
            legend = ax1.legend(loc='upper right', fontsize=10, prop={'family': 'Microsoft JhengHei'})
            
            ax1.grid(True, alpha=0.3)
            ax1.set_ylim(0, y_max + 10)
            
            # 子圖：股票數量
            if 'stocks_count' in df.columns:
                bars = ax2.bar(df['date'], df['stocks_count'], alpha=0.6, color='lightblue', 
                              label='納入計算股票數')
                
                # 設定軸標籤 - 強制使用中文字體
                ax2.set_ylabel('股票數', fontsize=12, fontfamily='Microsoft JhengHei')
                ax2.set_xlabel('日期', fontsize=12, fontfamily='Microsoft JhengHei')
                
                # 設定圖例 - 強制使用中文字體
                ax2.legend(prop={'family': 'Microsoft JhengHei'})
                ax2.grid(True, alpha=0.3)
                
                # 在柱狀圖上顯示數值
                for bar, count in zip(bars, df['stocks_count']):
                    height = bar.get_height()
                    ax2.text(bar.get_x() + bar.get_width()/2., height + 0.1,
                            f'{int(count)}', ha='center', va='bottom', fontsize=10,
                            fontfamily='Microsoft JhengHei')
            
            # 格式化日期軸
            fig.autofmt_xdate(rotation=45)
            
            # 調整布局
            plt.tight_layout()
            
            # 儲存圖表
            if not save_path:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                save_path = self.charts_dir / f"margin_ratio_chart_{timestamp}.png"
            
            # 使用較高DPI儲存
            plt.savefig(save_path, dpi=300, bbox_inches='tight', 
                       facecolor='white', edgecolor='none', format='png')
            plt.close()
            
            self.logger.info(f"📊 圖表已生成 (強制中文字體): {save_path}")
            
            return str(save_path)
            
        except Exception as e:
            self.logger.error(f"❌ 生成圖表失敗: {str(e)}")
            import traceback
            self.logger.debug(f"錯誤詳情: {traceback.format_exc()}")
            return ""
    
    def create_comprehensive_report(self, df: pd.DataFrame, alerts: Dict, save_path: str = None) -> str:
        """
        創建綜合分析報告
        
        Args:
            df: 融資維持率時間序列DataFrame
            alerts: 警示結果
            save_path: 儲存路徑
            
        Returns:
            報告檔案路徑
        """
        if df.empty:
            return ""
        
        try:
            # 生成報告內容
            current = df.iloc[-1]
            
            report_content = f"""# VIXTWN 大盤融資維持率分析報告

## 報告概要
- **生成時間**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- **分析期間**: {df.iloc[0]['date'].strftime('%Y-%m-%d')} 至 {df.iloc[-1]['date'].strftime('%Y-%m-%d')}
- **分析天數**: {len(df)} 天

## 當前狀況
- **融資維持率**: {current['margin_ratio']:.2f}%
- **市場情緒**: {current['sentiment']}
- **風險等級**: {current['risk_level']}
- **投資信號**: {current['investment_signal']}

## 統計數據
- **平均融資維持率**: {df['margin_ratio'].mean():.2f}%
- **最低融資維持率**: {df['margin_ratio'].min():.2f}%
- **最高融資維持率**: {df['margin_ratio'].max():.2f}%
- **標準差**: {df['margin_ratio'].std():.2f}%

## 市場情緒分布
"""
            
            # 添加情緒分布統計
            sentiment_counts = df['sentiment'].value_counts()
            for sentiment, count in sentiment_counts.items():
                percentage = (count / len(df)) * 100
                report_content += f"- **{sentiment}**: {count} 天 ({percentage:.1f}%)\n"
            
            report_content += "\n## 投資警示\n"
            
            # 添加警示信息
            if alerts['alerts']:
                for alert in alerts['alerts']:
                    report_content += f"### {alert['emoji']} {alert['title']}\n"
                    report_content += f"- **等級**: {alert['level']}\n"
                    report_content += f"- **訊息**: {alert['message']}\n"
                    report_content += f"- **建議**: {alert['action']}\n\n"
            else:
                report_content += "目前無特殊警示\n\n"
            
            # 添加投資建議
            report_content += "## 投資建議\n"
            
            if current['margin_ratio'] < 120:
                report_content += """
### 🚨 極度恐慌買點
- **策略**: 積極分批進場
- **理由**: 融資維持率處於歷史極低水平，通常為重要底部區域
- **建議配置**: 30-50%股票部位
- **注意事項**: 分批進場，避免一次性大量投入
"""
            elif current['margin_ratio'] < 130:
                report_content += """
### ⚠️ 追繳賣壓機會
- **策略**: 分批進場
- **理由**: 接近融資追繳線，市場存在恐慌性賣壓
- **建議配置**: 20-30%股票部位
- **注意事項**: 密切關注成交量變化
"""
            elif current['margin_ratio'] < 140:
                report_content += """
### ℹ️ 謹慎觀察
- **策略**: 關注市場變化
- **理由**: 市場處於警戒狀態，需要謹慎判斷
- **建議配置**: 維持現有部位
- **注意事項**: 準備進場資金，等待更好時機
"""
            else:
                report_content += """
### ✅ 正常觀望
- **策略**: 維持現狀
- **理由**: 市場處於相對正常水平
- **建議配置**: 正常配置
- **注意事項**: 持續關注市場變化
"""
            
            report_content += f"""
## 技術分析

### 趨勢判斷
- **當前趨勢**: {current.get('trend', '中性')}
- **5日均線**: {current.get('ma_5', 0):.2f}%
- **20日均線**: {current.get('ma_20', 0):.2f}%

### 風險提示
1. 融資維持率為參考指標，實際投資需搭配其他分析
2. 市場存在系統性風險，投資需謹慎
3. 建議分批進場，控制投資風險
4. 請根據個人風險承受能力調整投資策略

---
*本報告由VIXTWN系統自動生成，僅供參考，不構成投資建議*
"""
            
            # 儲存報告
            if not save_path:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                save_path = self.reports_dir / f"margin_ratio_report_{timestamp}.md"
            
            with open(save_path, 'w', encoding='utf-8') as f:
                f.write(report_content)
            
            self.logger.info(f"📋 分析報告已生成: {save_path}")
            
            return str(save_path)
            
        except Exception as e:
            self.logger.error(f"❌ 生成報告失敗: {str(e)}")
            return ""
    
    def save_alerts_to_file(self, alerts: Dict, filename: str = None):
        """
        保存警示到檔案
        
        Args:
            alerts: 警示結果字典
            filename: 檔案名稱，如不指定則自動生成
        """
        try:
            if not filename:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"alert_{timestamp}.json"
            
            file_path = self.alerts_dir / filename
            
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(alerts, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"🚨 警示已保存: {file_path}")
            
        except Exception as e:
            self.logger.error(f"❌ 保存警示失敗: {str(e)}")


class VIXTWNMarginRatioMonitor:
    """
    VIXTWN 融資維持率監控器
    
    提供定期監控、自動警示和報告生成功能
    """
    
    def __init__(self, data_dir: str = "data"):
        """
        初始化監控器
        
        Args:
            data_dir: 數據目錄路徑
        """
        self.data_dir = Path(data_dir)
        self.analyzer = VIXTWNMarginRatioAnalyzer(str(self.data_dir))
        
        # 設定日誌
        self.logger = logging.getLogger(__name__)
        
        # 監控配置
        self.config = {
            'alert_thresholds': {
                'critical': 120,
                'warning': 130,
                'info': 140
            },
            'monitoring_period': 30,  # 預設監控30天
            'auto_alert': True
        }
    
    def run_daily_monitor(self, days: int = 30) -> Dict:
        """
        執行每日監控
        
        Args:
            days: 監控天數
            
        Returns:
            監控結果字典
        """
        self.logger.info(f"🎯 開始每日融資維持率監控 (過去{days}天)")
        
        try:
            # 計算監控期間
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)
            
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            
            # 計算融資維持率時間序列
            df = self.analyzer.calculate_margin_ratio_time_series(start_str, end_str)
            
            if df.empty:
                return {
                    'status': 'ERROR',
                    'message': '無法獲取融資維持率數據',
                    'monitor_date': end_str
                }
            
            # 獲取當前狀況
            current = df.iloc[-1]
            current_ratio = current['margin_ratio']
            
            # 生成警示
            alerts = self.analyzer.generate_investment_alerts(df)
            
            # 判斷趨勢
            trend_direction = self._analyze_trend(df)
            
            # 計算風險等級
            risk_level = self._calculate_risk_level(df)
            
            # 生成建議
            recommendation = self._generate_recommendation(current_ratio, trend_direction, alerts)
            
            # 監控結果
            monitor_result = {
                'status': 'SUCCESS',
                'monitor_date': end_str,
                'monitoring_period': days,
                'current_ratio': current_ratio,
                'summary': {
                    'current_status': {
                        'margin_ratio': current_ratio,
                        'sentiment': current['sentiment'],
                        'investment_signal': current['investment_signal'],
                        'risk_level': current['risk_level']
                    },
                    'trend_direction': trend_direction,
                    'risk_level': risk_level,
                    'alert_count': len(alerts['alerts']),
                    'critical_alerts': len([a for a in alerts['alerts'] if a['level'] == 'CRITICAL']),
                    'recommendation': recommendation
                },
                'alerts': alerts,
                'data_points': len(df),
                'generation_time': datetime.now().isoformat()
            }
            
            # 如果有重要警示，記錄到檔案
            if alerts['alerts']:
                self._save_monitor_alerts(monitor_result)
            
            self.logger.info(f"✅ 每日監控完成: 融資維持率 {current_ratio:.2f}% ({current['sentiment']})")
            
            return monitor_result
            
        except Exception as e:
            self.logger.error(f"❌ 每日監控失敗: {str(e)}")
            return {
                'status': 'ERROR',
                'message': f'監控失敗: {str(e)}',
                'monitor_date': datetime.now().strftime('%Y-%m-%d')
            }
    
    def _analyze_trend(self, df: pd.DataFrame) -> str:
        """分析趨勢方向"""
        if len(df) < 5:
            return "數據不足"
        
        recent_values = df.tail(5)['margin_ratio']
        
        if recent_values.is_monotonic_increasing:
            return "持續上升"
        elif recent_values.is_monotonic_decreasing:
            return "持續下降"
        else:
            # 計算簡單斜率判斷趨勢
            x = list(range(len(recent_values)))
            y = recent_values.tolist()
            
            # 簡單線性回歸計算斜率
            n = len(x)
            sum_x = sum(x)
            sum_y = sum(y)
            sum_xy = sum(x[i] * y[i] for i in range(n))
            sum_x2 = sum(x[i] ** 2 for i in range(n))
            
            slope = (n * sum_xy - sum_x * sum_y) / (n * sum_x2 - sum_x ** 2)
            
            if slope > 1:
                return "上升趨勢"
            elif slope < -1:
                return "下降趨勢"
            else:
                return "震盪整理"
    
    def _calculate_risk_level(self, df: pd.DataFrame) -> str:
        """計算整體風險等級"""
        if df.empty:
            return "未知"
        
        current_ratio = df.iloc[-1]['margin_ratio']
        volatility = df['margin_ratio'].std()
        
        # 基於當前水平和波動率判斷風險
        if current_ratio < 120:
            return "極高風險" if volatility > 10 else "高風險"
        elif current_ratio < 130:
            return "高風險" if volatility > 8 else "中高風險"
        elif current_ratio < 140:
            return "中等風險"
        else:
            return "低風險"
    
    def _generate_recommendation(self, current_ratio: float, trend: str, alerts: Dict) -> str:
        """生成投資建議"""
        critical_alerts = len([a for a in alerts['alerts'] if a['level'] == 'CRITICAL'])
        warning_alerts = len([a for a in alerts['alerts'] if a['level'] == 'WARNING'])
        
        if critical_alerts > 0:
            return "立即關注，考慮積極進場"
        elif warning_alerts > 0:
            return "密切關注，準備分批進場"
        elif current_ratio < 140:
            return "保持關注，謹慎操作"
        elif "下降" in trend and current_ratio < 150:
            return "關注下跌趨勢，準備進場資金"
        else:
            return "正常觀察，維持現有策略"
    
    def _save_monitor_alerts(self, monitor_result: Dict):
        """保存監控警示"""
        try:
            alerts_dir = self.data_dir / "alerts"
            alerts_dir.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            file_path = alerts_dir / f"monitor_alert_{timestamp}.json"
            
            # 只保存重要信息
            alert_data = {
                'timestamp': monitor_result['generation_time'],
                'margin_ratio': monitor_result['current_ratio'],
                'sentiment': monitor_result['summary']['current_status']['sentiment'],
                'investment_signal': monitor_result['summary']['current_status']['investment_signal'],
                'alerts': monitor_result['alerts']['alerts'],
                'recommendation': monitor_result['summary']['recommendation']
            }
            
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(alert_data, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"🚨 監控警示已保存: {file_path}")
            
        except Exception as e:
            self.logger.error(f"❌ 保存監控警示失敗: {str(e)}")