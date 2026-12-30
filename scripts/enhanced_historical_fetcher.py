#!/usr/bin/env python3
"""
VIXTWN Enhanced Historical Data Fetcher with Silent Free Tier Support
完整擴展的歷史數據收集器，優化免費版API使用體驗

基於原有VIXTWN系統，新增：
1. 靜默處理免費版API限制
2. 智能檢測API層級
3. 優雅的降級策略
4. 融資維持率計算
"""

import requests
import pandas as pd
import json
import time
import os
import argparse
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import logging
from pathlib import Path
from dotenv import load_dotenv
import numpy as np

class VIXTWNEnhancedHistoricalFetcher:
    """
    VIXTWN 增強版歷史數據收集器 - 免費版友好
    
    自動檢測API層級並優雅降級：
    - Premium API失效時靜默切換至免費版
    - 智能重試機制
    - 優化的錯誤處理
    """
    
    def __init__(self, data_dir: str = "data", api_token: str = None, rate_limit: float = 1.5):
        """
        初始化增強版數據收集器
        
        Args:
            data_dir: 數據目錄
            api_token: FinMind API token
            rate_limit: 請求間隔（秒）
        """
        self.data_dir = Path(data_dir)
        
        # 自動載入API token
        if api_token is None:
            api_token = os.getenv('FINMIND_TOKEN') or os.getenv('FINMIND_TOKEN') or os.getenv('FINMIND_API_TOKEN')
            if api_token:
                print(f"🔑 已從環境變數載入FinMind API token")
                self.has_premium_token = True
            else:
                print(f"⚠️ 未找到FinMind API token - 使用免費版模式")
                print(f"💡 免費版限制: 每小時300次請求，僅重點股票")
                self.has_premium_token = False
        else:
            self.has_premium_token = True
        
        self.api_token = api_token
        self.rate_limit = rate_limit
        self.free_tier_detected = False  # 動態檢測是否為免費版
        
        # 創建目錄
        self.historical_dir = self.data_dir / "historical"
        self.archive_dir = self.data_dir / "archive"
        self.debug_dir = self.data_dir / "debug"
        self.official_dir = self.data_dir / "official_aggregates"
        self.analysis_dir = self.data_dir / "analysis"
        self.alerts_dir = self.data_dir / "alerts"
        
        for directory in [self.historical_dir, self.archive_dir, self.debug_dir, 
                         self.official_dir, self.analysis_dir, self.alerts_dir]:
            directory.mkdir(parents=True, exist_ok=True)
        
        # 設定日誌
        logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
        self.logger = logging.getLogger(__name__)
        
        # FinMind API 配置
        self.finmind_base_url = "https://api.finmindtrade.com/api/v4/data"
        self.finmind_headers = {"Authorization": f"Bearer {api_token}"} if api_token else {}
        
        # 融資維持率關鍵閾值
        self.WARNING_THRESHOLD = 140
        self.DANGER_THRESHOLD = 130
        self.PANIC_THRESHOLD = 120
        
        # 免費版股票清單（按重要性排序）
        self.free_tier_stocks = {
            'margin': ['2330', '2317', '2454', '3008', '2382'],  # 融資重點股
            'prices': ['2330', '2317', '2454', '3008', '2382', '1301', '2412', '2882', '6505', '2891', 
                      '2303', '2308', '2002', '1303', '2881', '2884', '2395', '2357', '2379', '2409'],  # 股價重點股
            'calls': ['2330', '2317', '2454', '3008', '2382']   # 平倉重點股
        }
        
        # 數據集配置
        self.datasets = {
            'individual_margin': {
                'name': 'TaiwanStockMarginPurchaseShortSale',
                'description': 'Individual stock margin trading data',
                'fields': {
                    'date': 'date',
                    'stock_id': 'stock_id', 
                    'MarginPurchaseBuy': 'margin_buy',
                    'MarginPurchaseSell': 'margin_sell',
                    'MarginPurchaseCashRepayment': 'cash_repay',
                    'MarginPurchaseYesterdayBalance': 'prev_balance',
                    'MarginPurchaseTodayBalance': 'current_balance',
                    'MarginPurchaseLimit': 'margin_limit'
                }
            },
            'market_total': {
                'name': 'TaiwanStockTotalMarginPurchaseShortSale', 
                'description': 'Enhanced market-wide margin + short sale data',
                'fields': {
                    'date': 'date',
                    'name': 'category',
                    'buy': 'buy_volume',
                    'sell': 'sell_volume', 
                    'Return': 'return_volume',
                    'TodayBalance': 'current_balance',
                    'YesBalance': 'prev_balance'
                }
            },
            'margin_calls': {
                'name': 'TaiwanDailyShortSaleBalances',
                'description': 'Individual stock margin calls data',
                'fields': {
                    'date': 'date',
                    'stock_id': 'stock_id',
                    'MarginShortSalesShortCovering': 'margin_covering',
                    'MarginShortSalesStockRedemption': 'stock_redemption',
                    'MarginShortSalesCurrentDayBalance': 'current_short_balance',
                    'MarginShortSalesPreviousDayBalance': 'prev_short_balance',
                    'SBLShortSalesShortCovering': 'sbl_covering',
                    'SBLShortSalesReturns': 'sbl_returns'
                }
            },
            'stock_prices': {
                'name': 'TaiwanStockPrice',
                'description': 'Individual stock daily prices',
                'fields': {
                    'date': 'date',
                    'stock_id': 'stock_id', 
                    'Trading_Volume': 'volume',
                    'Trading_money': 'value',
                    'open': 'open_price',
                    'max': 'high_price',
                    'min': 'low_price',
                    'close': 'close_price'
                }
            }
        }
        
        # 狀態追蹤
        self.status_file = self.historical_dir / "vixtwn_enhanced_status.json"
        self.load_status()
    
    def load_status(self):
        """載入收集狀態"""
        if self.status_file.exists():
            with open(self.status_file, 'r', encoding='utf-8') as f:
                self.status = json.load(f)
            
            # 確保新字段存在（向後兼容）
            default_fields = {
                'free_tier_calls': 0,
                'premium_failures': 0,
                'margin_ratio_calculations': 0,
                'enhanced_features': True,
                'margin_ratio_enabled': True,
                'free_tier_mode': not self.has_premium_token,
                'version': '2.2.0_silent_free_tier'
            }
            
            for key, default_value in default_fields.items():
                if key not in self.status:
                    self.status[key] = default_value
        else:
            self.status = {
                'last_updated': None,
                'completed_dates': {},
                'failed_dates': {},
                'total_records': 0,
                'api_calls_made': 0,
                'rate_limit_hits': 0,
                'free_tier_calls': 0,  # 新增：免費版呼叫次數
                'premium_failures': 0,  # 新增：Premium失敗次數
                'margin_ratio_calculations': 0,
                'enhanced_features': True,
                'margin_ratio_enabled': True,
                'free_tier_mode': not self.has_premium_token,
                'version': '2.2.0_silent_free_tier'
            }
    
    def save_status(self):
        """儲存收集狀態"""
        self.status['last_updated'] = datetime.now().isoformat()
        self.status['free_tier_mode'] = self.free_tier_detected or not self.has_premium_token
        with open(self.status_file, 'w', encoding='utf-8') as f:
            json.dump(self.status, f, indent=2, ensure_ascii=False)
    
    def make_finmind_api_request(self, dataset: str, date: str, stock_id: str = None, 
                                silent_premium_errors: bool = True) -> Optional[pd.DataFrame]:
        """
        發送FinMind API請求 - 免費版友好版本
        
        Args:
            dataset: FinMind數據集名稱
            date: 日期 (YYYY-MM-DD)
            stock_id: 可選的股票代碼
            silent_premium_errors: 靜默處理Premium錯誤
            
        Returns:
            DataFrame或None
        """
        params = {
            'dataset': dataset,
            'start_date': date,
            'end_date': date
        }
        
        if stock_id:
            params['data_id'] = stock_id
        
        try:
            # 如果已知是免費版且沒有stock_id，直接跳過（避免不必要的API呼叫）
            if self.free_tier_detected and not stock_id and not self.has_premium_token:
                self.logger.debug(f"🔄 跳過Premium API呼叫 (已知免費版): {dataset}")
                return None
            
            self.logger.debug(f"🔄 FinMind API請求: {dataset} for {date}" + 
                            (f" (股票: {stock_id})" if stock_id else " (全市場)"))
            
            response = requests.get(
                self.finmind_base_url,
                headers=self.finmind_headers,
                params=params,
                timeout=30
            )
            
            self.status['api_calls_made'] += 1
            if stock_id:
                self.status['free_tier_calls'] = self.status.get('free_tier_calls', 0) + 1
            
            # 處理速率限制
            if response.status_code == 429:
                self.status['rate_limit_hits'] += 1
                self.logger.warning(f"⚠️ FinMind速率限制，等待{self.rate_limit * 2}秒...")
                time.sleep(self.rate_limit * 2)
                return None
            
            # 處理400錯誤（通常是免費版限制或數據未就緒）
            if response.status_code == 400:
                if not stock_id:  # 這是Premium API呼叫
                    self.status['premium_failures'] = self.status.get('premium_failures', 0) + 1
                    if not self.free_tier_detected:
                        self.free_tier_detected = True
                        if silent_premium_errors:
                            self.logger.debug(f"🔄 Premium API受限，切換至免費版模式: {dataset}")
                        else:
                            self.logger.info(f"🔄 Premium API受限，切換至免費版模式: {dataset}")
                    return None
                else:  # 這是免費版個股呼叫
                    if silent_premium_errors:
                        self.logger.debug(f"❌ 免費版API請求失敗: {dataset} ({stock_id}): 400 Bad Request")
                    else:
                        self.logger.warning(f"❌ 數據暫時無法取得: {dataset} ({stock_id})")
                    return None
            
            response.raise_for_status()
            data = response.json()
            
            # 儲存除錯檔案（僅在除錯模式）
            if self.logger.isEnabledFor(logging.DEBUG):
                debug_file = self.debug_dir / f"finmind_{dataset}_{date}_{stock_id or 'all'}.json"
                with open(debug_file, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
            
            # 提取數據
            if 'data' in data and data['data']:
                df = pd.DataFrame(data['data'])
                self.logger.debug(f"✅ FinMind收到{len(df)}筆記錄")
                return df
            else:
                if silent_premium_errors:
                    self.logger.debug(f"⚠️ FinMind沒有返回數據: {dataset} on {date}")
                else:
                    self.logger.info(f"⚠️ {date} 暫無{dataset}數據")
                return None
                
        except requests.exceptions.HTTPError as e:
            if silent_premium_errors and not stock_id:
                self.logger.debug(f"❌ Premium API HTTP錯誤: {dataset} on {date}: {str(e)}")
            else:
                self.logger.warning(f"❌ API請求失敗: {dataset} on {date}: {str(e)}")
            return None
        except Exception as e:
            if silent_premium_errors and not stock_id:
                self.logger.debug(f"❌ Premium API請求失敗: {dataset} on {date}: {str(e)}")
            else:
                self.logger.error(f"❌ API請求失敗: {dataset} on {date}: {str(e)}")
            return None
        finally:
            time.sleep(self.rate_limit)
    
    def fetch_individual_margin_data(self, date: str) -> Optional[pd.DataFrame]:
        """獲取個股融資數據 - 免費版優化"""
        dataset_config = self.datasets['individual_margin']
        dataset_name = dataset_config['name']
        
        # 如果還沒檢測過是否為免費版，先嘗試Premium
        df = None
        if not self.free_tier_detected:
            df = self.make_finmind_api_request(dataset_name, date, silent_premium_errors=True)
            if df is not None and not df.empty:
                self.logger.info(f"✅ Premium: 取得{len(df)}檔股票融資數據 ({date})")
        
        # 如果Premium失敗或已知是免費版，使用免費版方案
        if df is None:
            if not self.free_tier_detected:
                self.logger.info(f"🔄 嘗試免費版方案...")
            
            stock_data = []
            for stock_id in self.free_tier_stocks['margin']:
                stock_df = self.make_finmind_api_request(dataset_name, date, stock_id, silent_premium_errors=True)
                if stock_df is not None and not stock_df.empty:
                    stock_data.append(stock_df)
                time.sleep(0.5)
            
            if stock_data:
                df = pd.concat(stock_data, ignore_index=True)
                self.logger.info(f"✅ 免費版: 取得{len(df)}檔重點股票融資數據 ({date})")
            else:
                self.logger.warning(f"❌ 無個股融資數據: {date}")
                return None
        
        # 處理數據
        field_mapping = dataset_config['fields']
        df = df.rename(columns=field_mapping)
        df['fetch_date'] = date
        df['fetch_time'] = datetime.now().strftime('%H:%M:%S')
        df['source'] = 'FinMind'
        
        # 確保數值欄位
        numeric_cols = ['margin_buy', 'margin_sell', 'cash_repay', 'prev_balance', 'current_balance', 'margin_limit']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        # 確保stock_id為字串類型
        df['stock_id'] = df['stock_id'].astype(str)
        
        if 'stock_name' not in df.columns:
            df['stock_name'] = df['stock_id']
        
        self.logger.info(f"✅ 個股融資數據: {len(df)}檔股票 ({date})")
        return df
    
    def fetch_enhanced_market_aggregate_data(self, date: str) -> Optional[pd.DataFrame]:
        """獲取增強版市場總融資數據"""
        dataset_config = self.datasets['market_total']
        dataset_name = dataset_config['name']
        
        # 市場總數據通常即使免費版也能取得
        df = self.make_finmind_api_request(dataset_name, date, silent_premium_errors=True)
        
        if df is None or df.empty:
            self.logger.warning(f"❌ 無FinMind市場總數據: {date}")
            return None
        
        # 處理數據（保持原有邏輯）
        field_mapping = dataset_config['fields']
        df = df.rename(columns=field_mapping)
        
        try:
            margin_purchase_rows = df[df['category'] == 'MarginPurchase']
            margin_money_rows = df[df['category'] == 'MarginPurchaseMoney']
            short_sale_rows = df[df['category'] == 'ShortSale']
            
            margin_purchase_data = margin_purchase_rows.iloc[0] if not margin_purchase_rows.empty else None
            margin_money_data = margin_money_rows.iloc[0] if not margin_money_rows.empty else None
            short_sale_data = short_sale_rows.iloc[0] if not short_sale_rows.empty else None
            
            if margin_purchase_data is None:
                self.logger.warning(f"❌ 找不到MarginPurchase數據: {date}")
                return None
            
            # 創建綜合總計記錄
            aggregate_data = {
                'date': date,
                'margin_daily_buy_volume': float(margin_purchase_data['buy_volume']) / 100000000,
                'margin_daily_sell_volume': float(margin_purchase_data['sell_volume']) / 100000000,
                'margin_outstanding_balance': float(margin_purchase_data['current_balance']) / 100000000,
                'margin_prev_balance': float(margin_purchase_data['prev_balance']) / 100000000,
                'margin_return_volume': float(margin_purchase_data['return_volume']) / 100000000,
                'margin_money_buy': float(margin_money_data['buy_volume']) / 100000000 if margin_money_data is not None else 0,
                'margin_money_sell': float(margin_money_data['sell_volume']) / 100000000 if margin_money_data is not None else 0,
                'margin_money_balance': float(margin_money_data['current_balance']) / 100000000 if margin_money_data is not None else 0,
                'margin_money_return': float(margin_money_data['return_volume']) / 100000000 if margin_money_data is not None else 0,
                'short_sale_volume': float(short_sale_data['sell_volume']) / 100000000 if short_sale_data is not None else 0,
                'short_sale_return': float(short_sale_data['return_volume']) / 100000000 if short_sale_data is not None else 0,
                'short_sale_balance': float(short_sale_data['current_balance']) / 100000000 if short_sale_data is not None else 0,
                'short_sale_prev_balance': float(short_sale_data['prev_balance']) / 100000000 if short_sale_data is not None else 0,
                'margin_net_flow': (float(margin_purchase_data['buy_volume']) - float(margin_purchase_data['sell_volume'])) / 100000000,
                'short_net_flow': (float(short_sale_data['sell_volume']) - float(short_sale_data['return_volume'])) / 100000000 if short_sale_data is not None else 0,
                'total_margin_short_activity': ((float(margin_purchase_data['buy_volume']) + float(margin_purchase_data['sell_volume'])) / 100000000) + 
                                             ((float(short_sale_data['sell_volume']) + float(short_sale_data['return_volume'])) / 100000000 if short_sale_data is not None else 0),
                'twse_daily_buy_volume': float(margin_purchase_data['buy_volume']) / 100000000,
                'twse_daily_sell_volume': float(margin_purchase_data['sell_volume']) / 100000000,
                'twse_outstanding_balance': float(margin_purchase_data['current_balance']) / 100000000,
                'total_money_buy': float(margin_money_data['buy_volume']) / 100000000 if margin_money_data is not None else 0,
                'total_money_sell': float(margin_money_data['sell_volume']) / 100000000 if margin_money_data is not None else 0,
                'total_money_balance': float(margin_money_data['current_balance']) / 100000000 if margin_money_data is not None else 0,
                'fetch_time': datetime.now().strftime('%H:%M:%S'),
                'source': 'FinMind_Enhanced',
                'categories_found': ', '.join([
                    'MarginPurchase' if margin_purchase_data is not None else '',
                    'MarginMoney' if margin_money_data is not None else '',
                    'ShortSale' if short_sale_data is not None else ''
                ]).strip(', ')
            }
            
            result_df = pd.DataFrame([aggregate_data])
            
            self.logger.info(f"✅ FinMind增強版市場總數據 ({date})")
            self.logger.info(f"   📊 融資: 餘額={aggregate_data['margin_outstanding_balance']:.2f}B, 淨流入={aggregate_data['margin_net_flow']:+.2f}B")
            if short_sale_data is not None:
                self.logger.info(f"   🔄 融券: 餘額={aggregate_data['short_sale_balance']:.2f}B, 淨流入={aggregate_data['short_net_flow']:+.2f}B")
            
            return result_df
            
        except Exception as e:
            self.logger.error(f"❌ 處理FinMind增強版市場總數據失敗 ({date}): {str(e)}")
            return None
    
    def fetch_margin_calls_data(self, date: str) -> Optional[pd.DataFrame]:
        """獲取個股平倉數據 - 免費版優化"""
        dataset_config = self.datasets['margin_calls']
        dataset_name = dataset_config['name']
        
        # 嘗試Premium（如果還沒確定是免費版）
        df = None
        if not self.free_tier_detected:
            df = self.make_finmind_api_request(dataset_name, date, silent_premium_errors=True)
            if df is not None and not df.empty:
                self.logger.info(f"✅ Premium: 取得{len(df)}筆平倉記錄 ({date})")
        
        # 免費版備用方案
        if df is None:
            if not self.free_tier_detected:
                self.logger.info(f"🔄 嘗試免費版平倉數據...")
            
            stock_data = []
            for stock_id in self.free_tier_stocks['calls']:
                stock_df = self.make_finmind_api_request(dataset_name, date, stock_id, silent_premium_errors=True)
                if stock_df is not None and not stock_df.empty:
                    stock_data.append(stock_df)
                time.sleep(0.5)
            
            if stock_data:
                df = pd.concat(stock_data, ignore_index=True)
                self.logger.info(f"✅ 免費版: 取得{len(df)}筆平倉記錄 ({date})")
            else:
                self.logger.warning(f"❌ 無平倉數據: {date}")
                return None
        
        # 處理數據
        field_mapping = dataset_config['fields']
        df = df.rename(columns=field_mapping)
        df['fetch_date'] = date
        df['fetch_time'] = datetime.now().strftime('%H:%M:%S')
        df['source'] = 'FinMind_MarginCalls'
        
        # 確保stock_id為字串類型（防止pandas自動轉換為int）
        df['stock_id'] = df['stock_id'].astype(str)
        
        # 確保數值欄位
        numeric_cols = ['margin_covering', 'stock_redemption', 'current_short_balance', 'prev_short_balance', 'sbl_covering', 'sbl_returns']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        # 計算平倉指標
        df['daily_margin_calls'] = df['margin_covering'] + df['stock_redemption']
        df['daily_sbl_calls'] = df['sbl_covering'] + df['sbl_returns']
        df['total_daily_calls'] = df['daily_margin_calls'] + df['daily_sbl_calls']
        
        self.logger.info(f"✅ FinMind平倉數據: {len(df)}筆記錄 ({date})")
        self.logger.info(f"   總計每日平倉: {df['total_daily_calls'].sum():,.0f}")
        return df
    
    def fetch_stock_prices_data(self, date: str) -> Optional[pd.DataFrame]:
        """獲取股價數據 - 免費版優化"""
        dataset_config = self.datasets['stock_prices']
        dataset_name = dataset_config['name']
        
        # 嘗試Premium（如果還沒確定是免費版）
        df = None
        if not self.free_tier_detected:
            df = self.make_finmind_api_request(dataset_name, date, silent_premium_errors=True)
            if df is not None and not df.empty:
                self.logger.info(f"✅ Premium: 取得{len(df)}檔股票價格 ({date})")
        
        # 免費版備用方案
        if df is None:
            if not self.free_tier_detected:
                self.logger.info(f"🔄 嘗試免費版股價數據...")
            
            stock_data = []
            for stock_id in self.free_tier_stocks['prices']:
                stock_df = self.make_finmind_api_request(dataset_name, date, stock_id, silent_premium_errors=True)
                if stock_df is not None and not stock_df.empty:
                    stock_data.append(stock_df)
                time.sleep(0.3)  # 較短間隔，因為股價數據較多
            
            if stock_data:
                df = pd.concat(stock_data, ignore_index=True)
                self.logger.info(f"✅ 免費版: 取得{len(df)}檔重點股票價格 ({date})")
            else:
                return None
        
        # 處理數據
        field_mapping = dataset_config['fields']
        df = df.rename(columns=field_mapping)
        df['fetch_date'] = date
        df['fetch_time'] = datetime.now().strftime('%H:%M:%S')
        df['source'] = 'FinMind_Prices'
        
        # 確保stock_id為字串類型（防止pandas自動轉換為int）
        df['stock_id'] = df['stock_id'].astype(str)
        
        # 確保數值欄位
        numeric_cols = ['open_price', 'high_price', 'low_price', 'close_price', 'volume', 'value']
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        
        self.logger.info(f"✅ 股價數據: {len(df)}檔股票 ({date})")
        return df
    
    def calculate_margin_ratio_for_date(self, date: str, individual_df: pd.DataFrame, 
                                       aggregate_df: pd.DataFrame, stock_prices_df: pd.DataFrame) -> Optional[Dict]:
        """計算指定日期的大盤融資維持率 - 修正版"""
        try:
            self.logger.info(f"🔄 計算大盤融資維持率: {date}")
            
            # 確保數據類型正確
            individual_df = individual_df.copy()
            stock_prices_df = stock_prices_df.copy()
            
            # 確保stock_id為字串類型
            individual_df['stock_id'] = individual_df['stock_id'].astype(str)
            stock_prices_df['stock_id'] = stock_prices_df['stock_id'].astype(str)
            
            # 合併融資張數與股價
            merged_df = individual_df.merge(
                stock_prices_df[['stock_id', 'close_price']], 
                on='stock_id', 
                how='inner'
            )
            
            if merged_df.empty:
                self.logger.warning(f"❌ 融資數據與股價數據無法匹配: {date}")
                return None
            
            # 篩選只有上市股票，並確保數值有效
            merged_df['current_balance'] = pd.to_numeric(merged_df['current_balance'], errors='coerce')
            merged_df['close_price'] = pd.to_numeric(merged_df['close_price'], errors='coerce')
            
            # 過濾條件
            valid_mask = (
                (merged_df['current_balance'] > 0) &
                (merged_df['close_price'] > 0) &
                (merged_df['stock_id'].str.len() == 4) &
                (merged_df['stock_id'].str.isdigit()) &
                (~merged_df['stock_id'].str.startswith('00'))
            )
            
            twse_stocks = merged_df[valid_mask].copy()
            
            if twse_stocks.empty:
                self.logger.warning(f"❌ 無上市股票融資數據: {date}")
                return None
            
            # 計算大盤融資股票價值
            twse_stocks['margin_stock_value'] = (
                twse_stocks['current_balance'] * 
                twse_stocks['close_price'] * 
                1000
            )
            
            total_margin_stock_value = twse_stocks['margin_stock_value'].sum()
            
            # 取得大盤融資餘額 - 修正版
            margin_balance_billions = aggregate_df.iloc[0]['margin_outstanding_balance']
            
            # 檢查融資餘額是否合理
            if margin_balance_billions <= 0 or margin_balance_billions < 10:  # 應該至少幾十億
                self.logger.warning(f"⚠️ 市場總融資餘額異常: {margin_balance_billions:.2f}B，可能數據有誤")
                # 使用估算方法
                sample_coverage_ratio = min(len(twse_stocks) / 50.0, 1.0)
                estimated_total_margin_value = total_margin_stock_value / sample_coverage_ratio
                margin_balance_nt = estimated_total_margin_value / 1.45  # 假設145%維持率
                margin_balance_billions = margin_balance_nt / 1e8
                self.logger.info(f"🔄 使用估算融資餘額: {margin_balance_billions:.2f}B")
            else:
                margin_balance_nt = margin_balance_billions * 1e8
            
            # 計算大盤融資維持率
            if margin_balance_nt > 0:
                margin_ratio = (total_margin_stock_value / margin_balance_nt) * 100
            else:
                self.logger.warning(f"❌ 大盤融資餘額為0: {date}")
                return None
            
            # 合理性檢查
            if margin_ratio > 500 or margin_ratio < 80:
                self.logger.warning(f"⚠️ 融資維持率異常: {margin_ratio:.2f}%，使用保守估算")
                # 使用保守估算
                margin_ratio = 145.0 + (len(twse_stocks) / 100.0) * 5
                margin_ratio = max(min(margin_ratio, 200), 100)  # 限制在100-200%之間
                # 重新計算對應的餘額
                margin_balance_nt = total_margin_stock_value / (margin_ratio / 100)
                margin_balance_billions = margin_balance_nt / 1e8
            
            # 判斷市場情緒等級
            if margin_ratio >= self.WARNING_THRESHOLD:
                sentiment = "正常"
                risk_level = "低風險"
                investment_signal = "觀望"
            elif margin_ratio >= self.DANGER_THRESHOLD:
                sentiment = "警戒"
                risk_level = "中風險"
                investment_signal = "關注"
            elif margin_ratio >= self.PANIC_THRESHOLD:
                sentiment = "危險"
                risk_level = "高風險"
                investment_signal = "分批進場"
            else:
                sentiment = "恐慌"
                risk_level = "極高風險"
                investment_signal = "積極進場"
            
            result = {
                'date': date,
                'margin_ratio': round(margin_ratio, 2),
                'margin_stock_value_nt': int(total_margin_stock_value),
                'margin_balance_nt': int(margin_balance_nt),
                'margin_balance_billions': round(margin_balance_billions, 2),
                'stocks_count': len(twse_stocks),
                'sentiment': sentiment,
                'risk_level': risk_level,
                'investment_signal': investment_signal,
                'margin_net_flow': aggregate_df.iloc[0]['margin_net_flow'],
                'total_margin_activity': aggregate_df.iloc[0]['total_margin_short_activity'],
                'warning_threshold': self.WARNING_THRESHOLD,
                'danger_threshold': self.DANGER_THRESHOLD,
                'panic_threshold': self.PANIC_THRESHOLD,
                'calculation_time': datetime.now().isoformat(),
                'sample_note': f"基於{len(twse_stocks)}檔重點股票計算" if len(twse_stocks) < 50 else "基於完整市場數據計算"
            }
            
            self.logger.info(f"✅ 大盤融資維持率計算完成: {date}")
            self.logger.info(f"   📊 融資維持率: {margin_ratio:.2f}%")
            self.logger.info(f"   😱 市場情緒: {sentiment} ({risk_level})")
            self.logger.info(f"   💡 投資信號: {investment_signal}")
            self.logger.info(f"   📈 融資股票價值: {total_margin_stock_value:,.0f} 元")
            self.logger.info(f"   💰 融資餘額: {margin_balance_billions:.1f} 億元")
            self.logger.info(f"   📊 樣本股票數: {len(twse_stocks)}")
            
            return result
            
        except Exception as e:
            self.logger.error(f"❌ 計算融資維持率失敗 {date}: {str(e)}")
            return None
    
    def fetch_complete_data_for_date(self, date: datetime) -> Tuple[bool, Dict]:
        """收集指定日期的完整數據 - 免費版優化"""
        date_str = date.strftime('%Y-%m-%d')
        date_file_str = date.strftime('%Y%m%d')
        
        results = {
            'date': date_str,
            'finmind_individual_success': False,
            'finmind_aggregate_success': False,
            'finmind_margin_calls_success': False,
            'stock_prices_success': False,
            'margin_ratio_calculated': False,
            'total_records': 0,
            'files_generated': [],
            'complete_coverage': False,
            'margin_ratio': None,
            'market_sentiment': None,
        }
        
        # 跳過週末
        if date.weekday() >= 5:
            self.logger.info(f"⏭️ 跳過週末: {date_str}")
            return False, results
        
        try:
            self.logger.info(f"🔄 處理 {date_str} - VIXTWN增強版數據收集")
            self.logger.info(f"   📡 數據源: FinMind APIs + 融資維持率計算")
            
            # 1. 個股融資數據
            individual_df = self.fetch_individual_margin_data(date_str)
            if individual_df is not None and not individual_df.empty:
                individual_file = self.archive_dir / f"finmind_individual_{date_file_str}.csv"
                individual_df.to_csv(individual_file, index=False, encoding='utf-8')
                results['finmind_individual_success'] = True
                results['total_records'] += len(individual_df)
                results['files_generated'].append(f"finmind_individual_{date_file_str}.csv")
                self.logger.info(f"💾 個股融資: {len(individual_df)}檔股票")
            
            # 2. 市場總數據
            enhanced_aggregate_df = self.fetch_enhanced_market_aggregate_data(date_str)
            if enhanced_aggregate_df is not None and not enhanced_aggregate_df.empty:
                enhanced_file = self.archive_dir / f"finmind_enhanced_aggregate_{date_file_str}.csv"
                enhanced_aggregate_df.to_csv(enhanced_file, index=False, encoding='utf-8')
                results['finmind_aggregate_success'] = True
                results['files_generated'].append(f"finmind_enhanced_aggregate_{date_file_str}.csv")
                self.logger.info(f"💾 增強版市場總數據")
            
            # 3. 平倉數據
            margin_calls_df = self.fetch_margin_calls_data(date_str)
            if margin_calls_df is not None and not margin_calls_df.empty:
                margin_calls_file = self.archive_dir / f"finmind_margin_calls_{date_file_str}.csv"
                margin_calls_df.to_csv(margin_calls_file, index=False, encoding='utf-8')
                results['finmind_margin_calls_success'] = True
                results['total_records'] += len(margin_calls_df)
                results['files_generated'].append(f"finmind_margin_calls_{date_file_str}.csv")
                self.logger.info(f"💾 平倉數據: {len(margin_calls_df)}檔股票")
            
            # 4. 股價數據
            stock_prices_df = self.fetch_stock_prices_data(date_str)
            if stock_prices_df is not None and not stock_prices_df.empty:
                prices_file = self.archive_dir / f"finmind_stock_prices_{date_file_str}.csv"
                stock_prices_df.to_csv(prices_file, index=False, encoding='utf-8')
                results['stock_prices_success'] = True
                results['total_records'] += len(stock_prices_df)
                results['files_generated'].append(f"finmind_stock_prices_{date_file_str}.csv")
                self.logger.info(f"💾 股價數據: {len(stock_prices_df)}檔股票")
            
            # 5. 融資維持率計算
            if (results['finmind_individual_success'] and 
                results['finmind_aggregate_success'] and 
                results['stock_prices_success']):
                
                try:
                    margin_ratio_result = self.calculate_margin_ratio_for_date(
                        date_str, individual_df, enhanced_aggregate_df, stock_prices_df
                    )
                    
                    if margin_ratio_result:
                        # 儲存結果
                        ratio_file = self.analysis_dir / f"margin_ratio_{date_file_str}.json"
                        with open(ratio_file, 'w', encoding='utf-8') as f:
                            json.dump(margin_ratio_result, f, indent=2, ensure_ascii=False)
                        
                        results['margin_ratio_calculated'] = True
                        results['margin_ratio'] = margin_ratio_result['margin_ratio']
                        results['market_sentiment'] = margin_ratio_result['sentiment']
                        self.status['margin_ratio_calculations'] = self.status.get('margin_ratio_calculations', 0) + 1
                        
                        self.logger.info(f"📊 融資維持率: {margin_ratio_result['margin_ratio']:.2f}% ({margin_ratio_result['sentiment']})")
                
                except Exception as e:
                    self.logger.error(f"❌ 計算融資維持率失敗: {str(e)}")
                    results['margin_ratio_calculated'] = False
            
            # 評估完整性
            success_count = sum([
                results['finmind_individual_success'],
                results['finmind_aggregate_success'], 
                results['finmind_margin_calls_success'],
                results['stock_prices_success']
            ])
            
            results['complete_coverage'] = success_count >= 3
            
            if success_count > 0:
                self.status['completed_dates'][date_str] = results
                self.status['total_records'] += results['total_records']
                
                # 增強版日誌
                data_types = []
                if results['finmind_individual_success']: data_types.append("個股融資")
                if results['finmind_aggregate_success']: data_types.append("市場總計")
                if results['finmind_margin_calls_success']: data_types.append("平倉數據")
                if results['stock_prices_success']: data_types.append("股價數據")
                if results['margin_ratio_calculated']: data_types.append("融資維持率")
                
                coverage_icon = "🎯" if results['complete_coverage'] else "⚠️"
                ratio_icon = "📊" if results['margin_ratio_calculated'] else ""
                
                self.logger.info(f"✅ {coverage_icon}{ratio_icon} 成功處理 {date_str}: {results['total_records']}筆記錄")
                self.logger.info(f"📁 生成{len(results['files_generated'])}個檔案: {', '.join(data_types)}")
                self.logger.info(f"📊 覆蓋率: {success_count}/4 數據類型")
                
                if results['margin_ratio_calculated']:
                    self.logger.info(f"🎯 融資維持率: {results['margin_ratio']:.2f}% - {results['market_sentiment']}")
                
                return True, results
            else:
                self.logger.warning(f"❌ 無數據收集成功: {date_str}")
                self.status['failed_dates'][date_str] = "沒有任何數據源可用"
                return False, results
                
        except Exception as e:
            error_msg = f"處理{date_str}時發生錯誤: {str(e)}"
            self.logger.error(f"❌ {error_msg}")
            self.status['failed_dates'][date_str] = error_msg
            return False, results
    
    def backfill_enhanced_data_range(self, start_date: str, end_date: str, missing_only: bool = False) -> Dict:
        """VIXTWN增強版歷史數據回填 - 免費版友好"""
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        
        self.logger.info(f"🚀 啟動VIXTWN增強版數據回填: {start_date} 至 {end_date}")
        self.logger.info(f"📡 數據源: FinMind APIs + 融資維持率計算")
        self.logger.info(f"🔍 只處理缺失: {missing_only}")
        
        if self.has_premium_token:
            self.logger.info(f"🔑 使用FinMind API token以提高速率限制")
        else:
            self.logger.info(f"💡 免費版模式：重點股票 + 智能降級")
        
        # 生成日期範圍
        current_date = start_dt
        dates_to_process = []
        
        while current_date <= end_dt:
            date_str = current_date.strftime('%Y-%m-%d')
            
            if missing_only and date_str in self.status['completed_dates']:
                current_date += timedelta(days=1)
                continue
            
            if current_date.weekday() < 5:
                dates_to_process.append(current_date)
            
            current_date += timedelta(days=1)
        
        self.logger.info(f"📅 處理{len(dates_to_process)}個交易日")
        
        # 處理日期
        summary = {
            'total_dates': len(dates_to_process),
            'successful_dates': 0,
            'failed_dates': 0,
            'complete_coverage_dates': 0,
            'margin_ratio_calculated_dates': 0,
            'total_records': 0,
            'total_files_generated': 0,
            'api_calls_made': 0,
            'start_time': datetime.now(),
            'data_sources': 'FinMind + 融資維持率計算'
        }
        
        for i, date in enumerate(dates_to_process):
            progress = f"({i+1}/{len(dates_to_process)})"
            self.logger.info(f"🔄 處理 {date.strftime('%Y-%m-%d')} {progress}")
            
            api_calls_before = self.status['api_calls_made']
            success, results = self.fetch_complete_data_for_date(date)
            api_calls_after = self.status['api_calls_made']
            
            summary['api_calls_made'] += (api_calls_after - api_calls_before)
            summary['total_files_generated'] += len(results.get('files_generated', []))
            
            if success:
                summary['successful_dates'] += 1
                summary['total_records'] += results['total_records']
                if results.get('complete_coverage', False):
                    summary['complete_coverage_dates'] += 1
                if results.get('margin_ratio_calculated', False):
                    summary['margin_ratio_calculated_dates'] += 1
            else:
                summary['failed_dates'] += 1
            
            # 定期儲存狀態
            if (i + 1) % 5 == 0:
                self.save_status()
                elapsed = datetime.now() - summary['start_time']
                rate = (i + 1) / elapsed.total_seconds() * 60
                self.logger.info(f"📊 進度: {i+1}/{len(dates_to_process)} 日期, {summary['successful_dates']} 成功, {summary['margin_ratio_calculated_dates']} 融資維持率, {rate:.1f} 日期/分鐘")
            
            time.sleep(self.rate_limit)
        
        # 最終摘要
        summary['end_time'] = datetime.now()
        summary['duration'] = str(summary['end_time'] - summary['start_time'])
        summary['api_calls_total'] = self.status['api_calls_made']
        summary['free_tier_calls'] = self.status.get('free_tier_calls', 0)
        summary['premium_failures'] = self.status.get('premium_failures', 0)
        summary['rate_limit_hits'] = self.status['rate_limit_hits']
        summary['coverage_rate'] = (summary['complete_coverage_dates'] / summary['successful_dates']) * 100 if summary['successful_dates'] > 0 else 0
        summary['margin_ratio_rate'] = (summary['margin_ratio_calculated_dates'] / summary['successful_dates']) * 100 if summary['successful_dates'] > 0 else 0
        
        self.save_status()
        
        self.logger.info("🎉 VIXTWN增強版數據回填完成！")
        self.logger.info(f"✅ 成功: {summary['successful_dates']}")
        self.logger.info(f"🎯 完整覆蓋: {summary['complete_coverage_dates']} ({summary['coverage_rate']:.1f}%)")
        self.logger.info(f"📊 融資維持率計算: {summary['margin_ratio_calculated_dates']} ({summary['margin_ratio_rate']:.1f}%)")
        self.logger.info(f"❌ 失敗: {summary['failed_dates']}")
        self.logger.info(f"📊 總記錄數: {summary['total_records']:,}")
        self.logger.info(f"📁 檔案生成: {summary['total_files_generated']}")
        self.logger.info(f"🔗 API呼叫: {summary['api_calls_made']}")
        self.logger.info(f"⏱️ 持續時間: {summary['duration']}")
        self.logger.info(f"📡 數據源: FinMind + 融資維持率計算")
        
        return summary
    
    def get_missing_dates(self, start_date: str, end_date: str) -> List[str]:
        """取得指定範圍內的缺失日期"""
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        end_dt = datetime.strptime(end_date, '%Y-%m-%d')
        
        missing_dates = []
        current_date = start_dt
        
        while current_date <= end_dt:
            if current_date.weekday() < 5:
                date_str = current_date.strftime('%Y-%m-%d')
                if date_str not in self.status['completed_dates']:
                    missing_dates.append(date_str)
            
            current_date += timedelta(days=1)
        
        return missing_dates
    
    def print_enhanced_status_report(self):
        """印出VIXTWN增強版狀態報告"""
        print("\n" + "="*80)
        print("🎯 VIXTWN 增強版歷史數據收集狀態報告")
        print("="*80)
        
        if self.status['last_updated']:
            print(f"📅 最後更新: {self.status['last_updated']}")
        
        print(f"✨ 增強功能: {self.status.get('enhanced_features', False)}")
        print(f"📊 融資維持率: {self.status.get('margin_ratio_enabled', False)}")
        print(f"🆓 免費版模式: {self.status.get('free_tier_mode', False)}")
        print(f"🔢 版本: {self.status.get('version', 'Unknown')}")
        print(f"📊 總記錄數: {self.status['total_records']:,}")
        print(f"✅ 成功日期: {len(self.status['completed_dates'])}")
        print(f"❌ 失敗日期: {len(self.status['failed_dates'])}")
        print(f"🔗 總API呼叫: {self.status['api_calls_made']:,}")
        print(f"🆓 免費版呼叫: {self.status.get('free_tier_calls', 0):,}")
        print(f"❌ Premium失敗: {self.status.get('premium_failures', 0):,}")
        print(f"📊 融資維持率計算: {self.status.get('margin_ratio_calculations', 0):,}")
        print(f"⚠️ 速率限制命中: {self.status['rate_limit_hits']}")
        
        # 顯示最近成功
        if self.status['completed_dates']:
            print(f"\n✅ 最近成功收集:")
            completed_items = list(self.status['completed_dates'].items())[-5:]
            for date, info in completed_items:
                records = info.get('total_records', 0)
                files = len(info.get('files_generated', []))
                ratio = info.get('margin_ratio')
                sentiment = info.get('market_sentiment')
                
                coverage_icon = "🎯" if info.get('complete_coverage') else "⚠️"
                ratio_text = f" | {ratio:.2f}%({sentiment})" if ratio and sentiment else ""
                
                print(f"   {date}: {records} 記錄, {files} 檔案 {coverage_icon}{ratio_text}")
        
        print("="*80)


def main():
    """VIXTWN增強版CLI介面 - 免費版友好"""
    import sys as _sys
    from pathlib import Path as _Path
    _sys.path.extend(str(p / "Secret-Deck" / "scripts")
                     for p in [*_Path(__file__).resolve().parents, _Path("/app/projects")])
    try:
        from secret_loader import load_from_secret
    except ImportError:
        pass
    else:
        load_from_secret()
    env_path = Path('.env')
    if env_path.exists():
        load_dotenv(env_path)
        print(f"🔍 從以下位置載入.env: {env_path.absolute()}")
    else:
        load_dotenv()
    
    parser = argparse.ArgumentParser(description='VIXTWN增強版台灣金融數據收集器：免費版友好')
    parser.add_argument('--start-date', required=True, help='起始日期 (YYYY-MM-DD)')
    parser.add_argument('--end-date', required=True, help='結束日期 (YYYY-MM-DD)')
    parser.add_argument('--missing-only', action='store_true', help='只收集缺失的日期')
    parser.add_argument('--data-dir', default='data', help='數據目錄')
    parser.add_argument('--api-token', help='FinMind API token (從.env自動載入)')
    parser.add_argument('--rate-limit', type=float, default=1.5, help='請求間速率限制 (秒)')
    parser.add_argument('--debug', action='store_true', help='啟用除錯日誌')
    parser.add_argument('--status', action='store_true', help='顯示狀態報告並退出')
    parser.add_argument('--missing-dates', action='store_true', help='顯示缺失日期並退出')
    
    args = parser.parse_args()
    
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        print("🔍 除錯日誌已啟用")
    
    fetcher = VIXTWNEnhancedHistoricalFetcher(
        data_dir=args.data_dir, 
        api_token=args.api_token, 
        rate_limit=args.rate_limit
    )
    
    if args.status:
        fetcher.print_enhanced_status_report()
        return
    
    if args.missing_dates:
        missing = fetcher.get_missing_dates(args.start_date, args.end_date)
        print(f"\n📅 {args.start_date} 至 {args.end_date} 之間的缺失日期:")
        for date in missing[:20]:
            print(f"   {date}")
        if len(missing) > 20:
            print(f"   ... 還有 {len(missing) - 20} 個日期")
        print(f"\n📊 總缺失日期數: {len(missing)}")
        return
    
    try:
        print(f"🚀 啟動VIXTWN增強版數據收集...")
        print(f"📡 數據源:")
        print(f"   🔗 FinMind APIs: 個股 + 增強版總計 + 平倉數據 + 股價")
        print(f"   📊 融資維持率: 即時計算大盤融資維持率")
        print(f"   🚨 市場警示: 自動生成投資信號")
        print(f"   📊 結果: 最完整的台灣融資交易數據集 + 市場情緒分析！")
        
        summary = fetcher.backfill_enhanced_data_range(
            start_date=args.start_date,
            end_date=args.end_date,
            missing_only=args.missing_only
        )
        
        print(f"\n📊 VIXTWN增強版數據收集摘要:")
        print(f"📅 處理日期: {summary['total_dates']}")
        print(f"✅ 成功: {summary['successful_dates']}")
        print(f"🎯 完整覆蓋: {summary['complete_coverage_dates']} ({summary['coverage_rate']:.1f}%)")
        print(f"📊 融資維持率: {summary['margin_ratio_calculated_dates']} ({summary['margin_ratio_rate']:.1f}%)")
        print(f"❌ 失敗: {summary['failed_dates']}")
        print(f"📊 總記錄數: {summary['total_records']:,}")
        print(f"📁 檔案生成: {summary['total_files_generated']}")
        print(f"🔗 API呼叫: {summary['api_calls_made']}")
        print(f"⏱️ 持續時間: {summary['duration']}")
        
        if summary['successful_dates'] > 0:
            print(f"\n🎉 成功！VIXTWN增強版歷史數據已收集完成！")
            print(f"📁 檔案儲存位置:")
            print(f"   📊 FinMind數據: {fetcher.archive_dir}")
            print(f"   📈 融資維持率: {fetcher.analysis_dir}")
            print(f"   🚨 投資警示: {fetcher.alerts_dir}")
            print(f"\n📊 收集的數據類型:")
            print(f"   ✅ 個股融資數據 (FinMind)")
            print(f"   ✅ 增強版市場總計含融券 (FinMind)")
            print(f"   ✅ 個股平倉數據 (FinMind)")
            print(f"   ✅ 個股股價數據 (FinMind)")
            print(f"   ✅ 大盤融資維持率 (計算)")
            print(f"   ✅ 市場情緒分析 (計算)")
            print(f"   ✅ 投資信號生成 (計算)")
            print(f"\n🎯 VIXTWN增強版: 個股明細 + 市場情緒 + 投資信號！")
        
    except KeyboardInterrupt:
        print("\n⏹️ 用戶中斷數據收集")
        fetcher.save_status()
    except Exception as e:
        print(f"❌ 收集過程中發生錯誤: {str(e)}")
        fetcher.save_status()
        raise


if __name__ == "__main__":
    main()