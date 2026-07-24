#!/usr/bin/env python3
"""
Fixed Taiwan Financial Data Fetcher - Using Working APIs
Based on research of current working endpoints (2025)
"""

import requests
import pandas as pd
import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path
import time
import pytz
from typing import Dict, List, Optional
import urllib3
from io import StringIO

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('data_fetcher.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class TaiwanDataFetcher:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/html, */*',
            'Accept-Language': 'zh-TW,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        })
        
        # Disable SSL verification for Taiwan sites
        self.session.verify = False
        
        # Taiwan timezone
        self.tz = pytz.timezone('Asia/Taipei')
        self.today = datetime.now(self.tz).strftime('%Y%m%d')
        self.today_readable = datetime.now(self.tz).strftime('%Y-%m-%d')
        
        # Create directories
        Path('data/daily').mkdir(parents=True, exist_ok=True)
        Path('data/archive').mkdir(parents=True, exist_ok=True)
        
    def fetch_twse_all_stocks(self) -> Optional[pd.DataFrame]:
        """Fetch all TWSE stocks daily data - CSV format"""
        try:
            logger.info("Fetching TWSE all stocks daily data...")
            
            # This API returns all stocks in CSV format - most reliable
            url = "https://www.twse.com.tw/exchangeReport/STOCK_DAY_ALL"
            params = {'response': 'open_data'}
            
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            # Parse CSV data
            csv_data = StringIO(response.text)
            df = pd.read_csv(csv_data)
            
            # Add metadata
            df['fetch_date'] = self.today_readable
            df['fetch_time'] = datetime.now(self.tz).strftime('%H:%M:%S')
            df['source'] = 'TWSE_ALL_STOCKS'
            
            logger.info(f"Successfully fetched {len(df)} TWSE stock records")
            return df
            
        except Exception as e:
            logger.error(f"Error fetching TWSE all stocks data: {e}")
            return None
    
    def fetch_twse_market_index(self) -> Optional[pd.DataFrame]:
        """Fetch TWSE market index data"""
        try:
            logger.info("Fetching TWSE market index data...")
            
            # Try different dates
            dates_to_try = [
                self.today,
                (datetime.now(self.tz) - timedelta(days=1)).strftime('%Y%m%d'),
                (datetime.now(self.tz) - timedelta(days=2)).strftime('%Y%m%d')
            ]
            
            for date_str in dates_to_try:
                try:
                    url = "https://www.twse.com.tw/exchangeReport/MI_INDEX"
                    params = {
                        'response': 'json',
                        'date': date_str,
                        'type': 'ALLBUT0999'
                    }
                    
                    response = self.session.get(url, params=params, timeout=30)
                    response.raise_for_status()
                    
                    try:
                        data = response.json()
                        
                        if data.get('stat') == 'OK' and data.get('data'):
                            df = pd.DataFrame(data['data'], columns=data.get('fields', []))
                            df['fetch_date'] = self.today_readable
                            df['fetch_time'] = datetime.now(self.tz).strftime('%H:%M:%S')
                            df['source'] = 'TWSE_MARKET_INDEX'
                            df['data_date'] = date_str
                            
                            logger.info(f"Successfully fetched {len(df)} TWSE index records for date {date_str}")
                            return df
                            
                    except json.JSONDecodeError:
                        logger.warning(f"TWSE index API returned non-JSON for date {date_str}")
                        continue
                        
                except Exception as e:
                    logger.warning(f"TWSE index failed for date {date_str}: {e}")
                    continue
            
            logger.error("All TWSE index endpoints failed")
            return None
            
        except Exception as e:
            logger.error(f"Error fetching TWSE index data: {e}")
            return None
    
    def fetch_twse_realtime_sample(self) -> Optional[pd.DataFrame]:
        """Fetch sample real-time data from major stocks"""
        try:
            logger.info("Fetching TWSE real-time sample data...")
            
            # Major Taiwan stocks for sample data
            major_stocks = ['2330', '2317', '2454', '1301', '2881']  # TSMC, Hon Hai, MediaTek, etc.
            stock_params = '|'.join([f'tse_{stock}.tw' for stock in major_stocks])
            
            url = "https://mis.twse.com.tw/stock/api/getStockInfo.jsp"
            params = {
                'ex_ch': stock_params,
                'json': '1',
                'delay': '0'
            }
            
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            try:
                data = response.json()
                
                if data.get('rtcode') == '0000' and data.get('msgArray'):
                    df = pd.DataFrame(data['msgArray'])
                    df['fetch_date'] = self.today_readable
                    df['fetch_time'] = datetime.now(self.tz).strftime('%H:%M:%S')
                    df['source'] = 'TWSE_REALTIME'
                    
                    logger.info(f"Successfully fetched {len(df)} real-time stock records")
                    return df
                    
            except json.JSONDecodeError:
                logger.warning("TWSE real-time API returned non-JSON")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching TWSE real-time data: {e}")
            return None
    
    def fetch_tpex_data(self) -> Optional[pd.DataFrame]:
        """Fetch TPEX (Over-the-counter) data using working endpoints"""
        try:
            logger.info("Fetching TPEX data...")
            
            # Try TPEX daily quotes API
            dates_to_try = [
                datetime.now(self.tz).strftime('%Y/%m/%d'),
                (datetime.now(self.tz) - timedelta(days=1)).strftime('%Y/%m/%d'),
                (datetime.now(self.tz) - timedelta(days=2)).strftime('%Y/%m/%d')
            ]
            
            for date_str in dates_to_try:
                try:
                    url = "https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes"
                    params = {
                        'response': 'json',
                        'date': date_str
                    }
                    
                    response = self.session.get(url, params=params, timeout=30)
                    response.raise_for_status()
                    
                    try:
                        data = response.json()
                        
                        if 'aaData' in data and data['aaData']:
                            df = pd.DataFrame(data['aaData'])
                            df['fetch_date'] = self.today_readable
                            df['fetch_time'] = datetime.now(self.tz).strftime('%H:%M:%S')
                            df['source'] = 'TPEX'
                            df['data_date'] = date_str
                            
                            logger.info(f"Successfully fetched {len(df)} TPEX records for date {date_str}")
                            return df
                            
                    except json.JSONDecodeError:
                        logger.warning(f"TPEX API returned non-JSON for date {date_str}")
                        continue
                        
                except Exception as e:
                    logger.warning(f"TPEX failed for date {date_str}: {e}")
                    continue
            
            logger.error("All TPEX endpoints failed")
            return None
            
        except Exception as e:
            logger.error(f"Error fetching TPEX data: {e}")
            return None
    
    def fetch_new_twse_api_data(self) -> Optional[pd.DataFrame]:
        """Fetch data from new TWSE OpenAPI"""
        try:
            logger.info("Fetching data from new TWSE OpenAPI...")
            
            # Try new OpenAPI endpoints
            endpoints = [
                "https://openapi.twse.com.tw/v1/exchangeReport/MI_INDEX",
                "https://openapi.twse.com.tw/v1/exchangeReport/FMSRFK_ALL",
                "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
            ]
            
            for i, url in enumerate(endpoints):
                try:
                    logger.info(f"Trying new API endpoint {i+1}/{len(endpoints)}")
                    
                    response = self.session.get(url, timeout=30)
                    response.raise_for_status()
                    
                    try:
                        data = response.json()
                        
                        if isinstance(data, list) and len(data) > 0:
                            df = pd.DataFrame(data)
                            df['fetch_date'] = self.today_readable
                            df['fetch_time'] = datetime.now(self.tz).strftime('%H:%M:%S')
                            df['source'] = f'TWSE_NEW_API_{i+1}'
                            
                            logger.info(f"Successfully fetched {len(df)} records from new API endpoint {i+1}")
                            return df
                            
                    except json.JSONDecodeError:
                        logger.warning(f"New API endpoint {i+1} returned non-JSON")
                        continue
                        
                except Exception as e:
                    logger.warning(f"New API endpoint {i+1} failed: {e}")
                    continue
            
            logger.warning("All new API endpoints failed")
            return None
            
        except Exception as e:
            logger.error(f"Error fetching new API data: {e}")
            return None
    
    def save_data(self, df: pd.DataFrame, source: str):
        """Save DataFrame to CSV files"""
        if df is None or df.empty:
            logger.warning(f"No data to save for {source}")
            return
        
        try:
            # Clean source name for filename
            clean_source = source.replace('_', '-').lower()
            
            # Daily file (overwrites each day)
            daily_file = f"data/daily/{clean_source}-latest.csv"
            df.to_csv(daily_file, index=False, encoding='utf-8')
            logger.info(f"Saved {source} daily data to {daily_file}")
            
            # Archive file (keeps historical data)
            archive_file = f"data/archive/{clean_source}-{self.today}.csv"
            df.to_csv(archive_file, index=False, encoding='utf-8')
            logger.info(f"Archived {source} data to {archive_file}")
            
            # Summary statistics
            stats = {
                'source': source,
                'date': self.today_readable,
                'records': len(df),
                'columns': list(df.columns),
                'file_size_kb': round(os.path.getsize(daily_file) / 1024, 2)
            }
            
            logger.info(f"{source} summary: {stats}")
            
        except Exception as e:
            logger.error(f"Error saving {source} data: {e}")
    
    def create_summary_report(self, results: Dict[str, pd.DataFrame]):
        """Create a summary report of all fetched data"""
        try:
            summary = {
                'fetch_timestamp': datetime.now(self.tz).isoformat(),
                'date': self.today_readable,
                'sources': {}
            }
            
            for source, df in results.items():
                if df is not None and not df.empty:
                    summary['sources'][source] = {
                        'status': 'success',
                        'records': len(df),
                        'columns': len(df.columns)
                    }
                else:
                    summary['sources'][source] = {
                        'status': 'failed',
                        'records': 0,
                        'columns': 0
                    }
            
            # Save summary
            summary_file = f"data/daily/fetch-summary-{self.today}.json"
            with open(summary_file, 'w', encoding='utf-8') as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Summary report saved to {summary_file}")
            
        except Exception as e:
            logger.error(f"Error creating summary report: {e}")
    
    def run(self):
        """Main execution function"""
        logger.info(f"Starting Taiwan financial data fetch for {self.today_readable}")
        logger.info("Using updated APIs based on 2025 research")
        
        results = {}
        
        # Fetch data from working sources
        results['TWSE_ALL_STOCKS'] = self.fetch_twse_all_stocks()
        time.sleep(2)
        
        results['TWSE_MARKET_INDEX'] = self.fetch_twse_market_index()
        time.sleep(2)
        
        results['TWSE_REALTIME'] = self.fetch_twse_realtime_sample()
        time.sleep(2)
        
        results['TPEX'] = self.fetch_tpex_data()
        time.sleep(2)
        
        results['TWSE_NEW_API'] = self.fetch_new_twse_api_data()
        
        # Save all data
        for source, df in results.items():
            self.save_data(df, source)
        
        # Create summary report
        self.create_summary_report(results)
        
        # Log final status
        successful = sum(1 for df in results.values() if df is not None and not df.empty)
        logger.info(f"Data fetch completed: {successful}/{len(results)} sources successful")
        
        if successful > 0:
            logger.info("🎉 SUCCESS: At least one data source worked!")
            logger.info("Key changes made:")
            logger.info("- Using STOCK_DAY_ALL API for all stocks (CSV format)")
            logger.info("- Using MI_INDEX for market data")
            logger.info("- Using real-time API for sample data")
            logger.info("- Using TPEX daily quotes API")
            logger.info("- Added new OpenAPI endpoints")
        
        return results

def main():
    """Main entry point"""
    fetcher = TaiwanDataFetcher()
    results = fetcher.run()
    
    # Exit with success if any data was fetched
    successful = sum(1 for df in results.values() if df is not None and not df.empty)
    if successful == 0:
        logger.error("No data was successfully fetched from any source")
        exit(1)
    else:
        logger.info("✅ Data fetch completed successfully!")

if __name__ == "__main__":
    main()