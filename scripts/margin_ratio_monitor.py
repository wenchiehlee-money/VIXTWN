#!/usr/bin/env python3
"""
VIXTWN 融資維持率監控腳本
Taiwan Stock Market Margin Maintenance Ratio Monitor

提供每日監控、警示生成、趨勢分析等功能
可作為獨立腳本運行或整合到現有系統中
"""

import argparse
import sys
import json
import os
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
import logging
import warnings
warnings.filterwarnings('ignore')

# 載入環境變數
try:
    from dotenv import load_dotenv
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
        if os.getenv('FINMIND_TOKEN'):
            print("🔑 已從環境變數載入FinMind API token")
        else:
            print("⚠️ 未找到FinMind API token - 使用免費版 (300 requests/hour)")
            print("💡 在.env檔案中新增 FINMIND_TOKEN=your_token 以提高限制")
    else:
        print("⚠️ 未找到FinMind API token - 使用免費版 (300 requests/hour)")
        print("💡 在.env檔案中新增 FINMIND_TOKEN=your_token 以提高限制")
except ImportError:
    print("⚠️ 未找到FinMind API token - 使用免費版 (300 requests/hour)")
    print("💡 在.env檔案中新增 FINMIND_TOKEN=your_token 以提高限制")

# 導入VIXTWN模組
try:
    from enhanced_historical_fetcher import VIXTWNEnhancedHistoricalFetcher
    from vixtwn_margin_ratio_module import VIXTWNMarginRatioAnalyzer, VIXTWNMarginRatioMonitor
except ImportError as e:
    print(f"❌ 導入模組失敗: {e}")
    print("請確保以下檔案存在於同一目錄:")
    print("  - enhanced_historical_fetcher.py")
    print("  - vixtwn_margin_ratio_module.py")
    sys.exit(1)

class VIXTWNMarginRatioSystem:
    """
    VIXTWN 融資維持率完整系統
    
    整合數據收集、分析、監控和警示功能
    """
    
    def __init__(self, data_dir: str = "data", api_token: str = None):
        """
        初始化系統
        
        Args:
            data_dir: 數據目錄
            api_token: FinMind API token
        """
        self.data_dir = Path(data_dir)
        
        # 如果沒有提供 API token，嘗試從環境變數獲取
        if not api_token:
            api_token = os.getenv('FINMIND_TOKEN') or os.getenv('FINMIND_API_TOKEN') or os.getenv('FINDMIND_GMAIL_TOKEN')
        
        self.api_token = api_token
        
        # 初始化組件
        self.fetcher = VIXTWNEnhancedHistoricalFetcher(
            data_dir=str(self.data_dir), 
            api_token=api_token
        )
        self.analyzer = VIXTWNMarginRatioAnalyzer(str(self.data_dir))
        self.monitor = VIXTWNMarginRatioMonitor(str(self.data_dir))
        
        # 設定日誌
        self.logger = logging.getLogger(__name__)
        
        # 創建必要目錄
        self.reports_dir = self.data_dir / "reports"
        self.notifications_dir = self.data_dir / "notifications"
        for directory in [self.reports_dir, self.notifications_dir]:
            directory.mkdir(parents=True, exist_ok=True)
    
    def collect_data_with_margin_ratio(self, start_date: str, end_date: str, missing_only: bool = False) -> dict:
        """
        收集數據並計算融資維持率
        
        Args:
            start_date: 起始日期 (YYYY-MM-DD)
            end_date: 結束日期 (YYYY-MM-DD)
            missing_only: 只收集缺失數據
            
        Returns:
            收集結果摘要
        """
        self.logger.info(f"🚀 啟動VIXTWN完整系統數據收集")
        self.logger.info(f"📅 期間: {start_date} 至 {end_date}")
        self.logger.info(f"🔍 只收集缺失: {missing_only}")
        
        # 執行數據收集
        summary = self.fetcher.backfill_enhanced_data_range(
            start_date=start_date,
            end_date=end_date,
            missing_only=missing_only
        )
        
        self.logger.info(f"✅ 數據收集完成")
        self.logger.info(f"   成功日期: {summary['successful_dates']}")
        self.logger.info(f"   融資維持率計算: {summary.get('margin_ratio_calculated_dates', 0)}")
        
        return summary
    
    def run_comprehensive_analysis(self, start_date: str, end_date: str) -> dict:
        """
        執行綜合分析
        
        Args:
            start_date: 起始日期 (YYYY-MM-DD)
            end_date: 結束日期 (YYYY-MM-DD)
            
        Returns:
            分析結果
        """
        self.logger.info(f"📊 執行綜合融資維持率分析")
        
        # 計算時間序列
        df = self.analyzer.calculate_margin_ratio_time_series(start_date, end_date)
        
        if df.empty:
            self.logger.warning("❌ 無數據進行分析")
            return {}
        
        # 生成警示
        alerts = self.analyzer.generate_investment_alerts(df)
        
        # 創建圖表
        chart_path = self.analyzer.create_margin_ratio_chart(df, 
            title=f"VIXTWN大盤融資維持率分析 ({start_date} ~ {end_date})")
        
        # 創建綜合報告
        report_path = self.analyzer.create_comprehensive_report(df, alerts)
        
        # 儲存警示
        self.analyzer.save_alerts_to_file(alerts, f"comprehensive_alerts_{end_date.replace('-', '')}.json")
        
        result = {
            'analysis_period': f"{start_date} to {end_date}",
            'total_days': len(df),
            'data_summary': self._generate_data_summary(df),
            'alerts': alerts,
            'chart_path': chart_path,
            'report_path': report_path,
            'investment_recommendations': self._generate_investment_recommendations(df, alerts)
        }
        
        self._print_comprehensive_results(result)
        
        return result
    
    def run_daily_monitoring(self, days: int = 30, alert_threshold: float = 140) -> dict:
        """
        執行每日監控
        
        Args:
            days: 監控天數
            alert_threshold: 警示閾值
            
        Returns:
            監控結果
        """
        self.logger.info(f"🎯 執行每日融資維持率監控")
        self.logger.info(f"📅 監控天數: {days}")
        self.logger.info(f"🚨 警示閾值: {alert_threshold}%")
        
        # 執行監控
        result = self.monitor.run_daily_monitor(days)
        
        # 檢查是否需要發送通知
        self._check_and_send_notifications(result, alert_threshold)
        
        # 生成每日摘要
        daily_summary = self._generate_daily_summary(result)
        
        # 儲存每日摘要
        summary_file = self.reports_dir / f"daily_summary_{datetime.now().strftime('%Y%m%d')}.json"
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(daily_summary, f, indent=2, ensure_ascii=False, default=str)
        
        result['daily_summary'] = daily_summary
        result['summary_file'] = str(summary_file)
        
        # 打印監控結果
        self._print_monitoring_results(result)
        
        return result
    
    def check_market_opportunities(self, days: int = 60) -> dict:
        """
        檢查市場機會
        
        Args:
            days: 檢查天數
            
        Returns:
            機會分析結果
        """
        self.logger.info(f"🔍 檢查市場投資機會")
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        start_str = start_date.strftime('%Y-%m-%d')
        end_str = end_date.strftime('%Y-%m-%d')
        
        # 計算融資維持率
        df = self.analyzer.calculate_margin_ratio_time_series(start_str, end_str)
        
        if df.empty:
            return {'opportunities': [], 'recommendation': '無法分析'}
        
        opportunities = []
        current_ratio = df.iloc[-1]['margin_ratio']
        
        # 檢查各種機會
        # 1. 恐慌性買點
        if current_ratio < 120:
            opportunities.append({
                'type': 'PANIC_BUY',
                'priority': 'CRITICAL',
                'title': '恐慌性買點機會',
                'description': f'融資維持率{current_ratio:.2f}%處於極低水平',
                'action': '積極分批進場',
                'confidence': '極高',
                'expected_return': '15-30%',
                'timeframe': '3-6個月'
            })
        
        # 2. 追繳賣壓機會
        elif current_ratio < 130:
            opportunities.append({
                'type': 'MARGIN_CALL',
                'priority': 'HIGH', 
                'title': '追繳賣壓機會',
                'description': f'融資維持率{current_ratio:.2f}%接近追繳線',
                'action': '分批進場',
                'confidence': '高',
                'expected_return': '10-20%',
                'timeframe': '2-4個月'
            })
        
        # 3. 趨勢反轉機會
        if len(df) >= 5:
            recent_ratios = df.tail(5)['margin_ratio']
            if recent_ratios.is_monotonic_decreasing and current_ratio < 135:
                opportunities.append({
                    'type': 'TREND_REVERSAL',
                    'priority': 'MEDIUM',
                    'title': '趨勢反轉機會',
                    'description': '連續下降後可能出現反彈',
                    'action': '準備進場資金',
                    'confidence': '中',
                    'expected_return': '8-15%',
                    'timeframe': '1-3個月'
                })
        
        # 4. 歷史低點機會
        if len(df) >= 20:
            historical_low = df['margin_ratio'].quantile(0.1)
            if current_ratio <= historical_low:
                opportunities.append({
                    'type': 'HISTORICAL_LOW',
                    'priority': 'HIGH',
                    'title': '歷史低點機會', 
                    'description': f'當前水平處於歷史10%分位數({historical_low:.2f}%)',
                    'action': '重點關注，準備大額進場',
                    'confidence': '高',
                    'expected_return': '20-40%',
                    'timeframe': '6-12個月'
                })
        
        # 生成總體建議
        if opportunities:
            if any(op['priority'] == 'CRITICAL' for op in opportunities):
                overall_recommendation = '立即執行投資計劃'
            elif any(op['priority'] == 'HIGH' for op in opportunities):
                overall_recommendation = '積極準備投資'
            else:
                overall_recommendation = '關注市場變化'
        else:
            overall_recommendation = '等待更好機會'
        
        result = {
            'check_date': end_str,
            'analysis_period': f"{start_str} to {end_str}",
            'current_ratio': current_ratio,
            'opportunities': opportunities,
            'opportunity_count': len(opportunities),
            'overall_recommendation': overall_recommendation,
            'risk_level': df.iloc[-1]['risk_level'],
            'market_sentiment': df.iloc[-1]['sentiment']
        }
        
        self._print_opportunity_analysis(result)
        
        return result
    
    def generate_weekly_report(self) -> dict:
        """
        生成週報
        
        Returns:
            週報數據
        """
        self.logger.info(f"📋 生成VIXTWN週報")
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7)
        
        start_str = start_date.strftime('%Y-%m-%d')
        end_str = end_date.strftime('%Y-%m-%d')
        
        # 計算本週數據
        df_week = self.analyzer.calculate_margin_ratio_time_series(start_str, end_str)
        
        # 計算過去一個月數據用於比較
        month_start = end_date - timedelta(days=30)
        df_month = self.analyzer.calculate_margin_ratio_time_series(
            month_start.strftime('%Y-%m-%d'), end_str
        )
        
        if df_week.empty and df_month.empty:
            return {'error': '無足夠數據生成週報'}
        
        # 週報內容
        weekly_report = {
            'report_type': 'WEEKLY',
            'report_date': end_str,
            'period': f"{start_str} to {end_str}",
            'week_summary': self._generate_week_summary(df_week) if not df_week.empty else {},
            'month_comparison': self._generate_month_comparison(df_week, df_month),
            'key_events': self._identify_key_events(df_week) if not df_week.empty else [],
            'outlook': self._generate_market_outlook(df_month) if not df_month.empty else {},
            'action_items': self._generate_action_items(df_week) if not df_week.empty else []
        }
        
        # 儲存週報
        report_file = self.reports_dir / f"weekly_report_{end_date.strftime('%Y%m%d')}.json"
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(weekly_report, f, indent=2, ensure_ascii=False, default=str)
        
        weekly_report['report_file'] = str(report_file)
        
        self._print_weekly_report(weekly_report)
        
        return weekly_report
    
    def _generate_data_summary(self, df: pd.DataFrame) -> dict:
        """生成數據摘要"""
        if df.empty:
            return {}
        
        return {
            'total_days': len(df),
            'date_range': f"{df.iloc[0]['date'].strftime('%Y-%m-%d')} to {df.iloc[-1]['date'].strftime('%Y-%m-%d')}",
            'current_ratio': df.iloc[-1]['margin_ratio'],
            'average_ratio': df['margin_ratio'].mean(),
            'min_ratio': df['margin_ratio'].min(),
            'max_ratio': df['margin_ratio'].max(),
            'volatility': df['margin_ratio'].std(),
            'sentiment_distribution': df['sentiment'].value_counts().to_dict()
        }
    
    def _generate_investment_recommendations(self, df: pd.DataFrame, alerts: dict) -> list:
        """生成投資建議"""
        recommendations = []
        
        if df.empty:
            return recommendations
        
        current_ratio = df.iloc[-1]['margin_ratio']
        sentiment = df.iloc[-1]['sentiment']
        
        # 基於當前狀況的建議
        if current_ratio < 120:
            recommendations.append({
                'priority': 'HIGH',
                'type': 'BUY',
                'title': '積極進場建議',
                'rationale': f'融資維持率{current_ratio:.2f}%處於恐慌水平，歷史顯示為重要買點',
                'suggested_allocation': '30-50%',
                'timeframe': '立即執行',
                'risk_level': '低'
            })
        elif current_ratio < 130:
            recommendations.append({
                'priority': 'MEDIUM',
                'type': 'BUY',
                'title': '分批進場建議',
                'rationale': f'融資維持率{current_ratio:.2f}%接近追繳線，可適度進場',
                'suggested_allocation': '15-25%',
                'timeframe': '1-2週內',
                'risk_level': '中'
            })
        elif current_ratio < 140:
            recommendations.append({
                'priority': 'LOW',
                'type': 'WATCH',
                'title': '密切關注建議',
                'rationale': f'融資維持率{current_ratio:.2f}%處於警戒水平，準備進場',
                'suggested_allocation': '5-10%',
                'timeframe': '持續觀察',
                'risk_level': '中'
            })
        else:
            recommendations.append({
                'priority': 'LOW',
                'type': 'HOLD',
                'title': '維持現狀建議',
                'rationale': f'融資維持率{current_ratio:.2f}%處於正常水平',
                'suggested_allocation': '維持現有部位',
                'timeframe': '持續觀察',
                'risk_level': '低'
            })
        
        return recommendations
    
    def _check_and_send_notifications(self, result: dict, threshold: float):
        """檢查並發送通知"""
        if not result or result.get('status') != 'SUCCESS':
            return
        
        current_ratio = result.get('current_ratio')
        if current_ratio is None:
            return
        
        # 檢查是否需要通知
        notifications = []
        
        if current_ratio < 120:
            notifications.append({
                'level': 'CRITICAL',
                'title': '恐慌級融資維持率警示',
                'message': f'融資維持率{current_ratio:.2f}%，極度恐慌，積極進場時機！',
                'urgency': 'HIGH'
            })
        elif current_ratio < 130:
            notifications.append({
                'level': 'WARNING',
                'title': '追繳級融資維持率警示',
                'message': f'融資維持率{current_ratio:.2f}%，追繳賣壓，分批進場時機',
                'urgency': 'MEDIUM'
            })
        elif current_ratio < threshold:
            notifications.append({
                'level': 'INFO',
                'title': '融資維持率關注提醒',
                'message': f'融資維持率{current_ratio:.2f}%，低於設定閾值{threshold}%',
                'urgency': 'LOW'
            })
        
        # 儲存通知
        if notifications:
            notification_file = self.notifications_dir / f"notifications_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(notification_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'timestamp': datetime.now().isoformat(),
                    'notifications': notifications
                }, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"🚨 通知已儲存: {notification_file}")
    
    def _generate_daily_summary(self, result: dict) -> dict:
        """生成每日摘要"""
        if result.get('status') != 'SUCCESS':
            return {
                'date': result.get('monitor_date'),
                'status': 'ERROR',
                'message': result.get('message', '監控失敗'),
                'generation_time': datetime.now().isoformat()
            }
        
        summary = result.get('summary', {})
        current_status = summary.get('current_status', {})
        
        return {
            'date': result.get('monitor_date'),
            'status': 'SUCCESS',
            'margin_ratio': current_status.get('margin_ratio'),
            'sentiment': current_status.get('sentiment'),
            'investment_signal': current_status.get('investment_signal'),
            'risk_level': current_status.get('risk_level'),
            'trend_direction': summary.get('trend_direction'),
            'alert_count': summary.get('alert_count', 0),
            'critical_alerts': summary.get('critical_alerts', 0),
            'recommendation': summary.get('recommendation'),
            'data_points': result.get('data_points', 0),
            'generation_time': datetime.now().isoformat()
        }
    
    def _generate_week_summary(self, df: pd.DataFrame) -> dict:
        """生成週摘要"""
        if df.empty:
            return {}
        
        return {
            'start_ratio': df.iloc[0]['margin_ratio'],
            'end_ratio': df.iloc[-1]['margin_ratio'],
            'week_change': df.iloc[-1]['margin_ratio'] - df.iloc[0]['margin_ratio'],
            'week_change_pct': ((df.iloc[-1]['margin_ratio'] - df.iloc[0]['margin_ratio']) / df.iloc[0]['margin_ratio']) * 100,
            'min_ratio': df['margin_ratio'].min(),
            'max_ratio': df['margin_ratio'].max(),
            'avg_ratio': df['margin_ratio'].mean(),
            'volatility': df['margin_ratio'].std(),
            'trading_days': len(df)
        }
    
    def _generate_month_comparison(self, df_week: pd.DataFrame, df_month: pd.DataFrame) -> dict:
        """生成月度比較"""
        if df_month.empty:
            return {}
        
        month_avg = df_month['margin_ratio'].mean()
        week_avg = df_week['margin_ratio'].mean() if not df_week.empty else month_avg
        
        return {
            'month_average': month_avg,
            'week_average': week_avg,
            'vs_month_avg': week_avg - month_avg,
            'month_trend': '上升' if df_month.iloc[-1]['margin_ratio'] > df_month.iloc[0]['margin_ratio'] else '下降',
            'month_volatility': df_month['margin_ratio'].std()
        }
    
    def _identify_key_events(self, df: pd.DataFrame) -> list:
        """識別關鍵事件"""
        events = []
        
        if df.empty:
            return events
        
        # 檢查大幅變動
        for i in range(1, len(df)):
            change = df.iloc[i]['margin_ratio'] - df.iloc[i-1]['margin_ratio']
            if abs(change) > 5:  # 變動超過5%
                events.append({
                    'date': df.iloc[i]['date'].strftime('%Y-%m-%d'),
                    'type': '大幅變動',
                    'description': f'融資維持率{change:+.2f}%變動',
                    'impact': '高' if abs(change) > 10 else '中'
                })
        
        # 檢查閾值突破
        for i, row in df.iterrows():
            ratio = row['margin_ratio']
            date = row['date'].strftime('%Y-%m-%d')
            
            if ratio < 120:
                events.append({
                    'date': date,
                    'type': '閾值突破',
                    'description': f'跌破恐慌線120% (當前{ratio:.2f}%)',
                    'impact': '極高'
                })
            elif ratio < 130:
                events.append({
                    'date': date,
                    'type': '閾值突破',
                    'description': f'跌破危險線130% (當前{ratio:.2f}%)',
                    'impact': '高'
                })
        
        return events[-5:]  # 返回最近5個事件
    
    def _generate_market_outlook(self, df: pd.DataFrame) -> dict:
        """生成市場展望"""
        if df.empty:
            return {}
        
        current_ratio = df.iloc[-1]['margin_ratio']
        
        # 基於當前水平的展望
        if current_ratio < 120:
            outlook = '極度樂觀'
            reasoning = '融資維持率處於歷史低位，大盤反彈概率極高'
            probability = '90%+'
        elif current_ratio < 130:
            outlook = '謹慎樂觀'
            reasoning = '融資維持率偏低，短期有反彈機會'
            probability = '70-80%'
        elif current_ratio < 140:
            outlook = '中性偏空'
            reasoning = '融資維持率處於警戒水平，需關注後續變化'
            probability = '50-60%'
        else:
            outlook = '中性'
            reasoning = '融資維持率正常，市場處於平衡狀態'
            probability = '40-50%'
        
        return {
            'outlook': outlook,
            'reasoning': reasoning,
            'probability': probability,
            'timeframe': '未來1-3個月',
            'key_risks': ['政策變化', '國際情勢', '經濟數據'],
            'key_opportunities': ['技術性反彈', '價值投資機會', '長期配置時機']
        }
    
    def _generate_action_items(self, df: pd.DataFrame) -> list:
        """生成行動項目"""
        if df.empty:
            return []
        
        actions = []
        current_ratio = df.iloc[-1]['margin_ratio']
        
        if current_ratio < 120:
            actions.extend([
                '立即檢視投資組合現金部位',
                '準備分批進場策略',
                '關注重點標的技術面',
                '設定停利停損點位'
            ])
        elif current_ratio < 130:
            actions.extend([
                '準備投資資金',
                '制定進場時間表',
                '監控市場成交量變化',
                '評估個股基本面'
            ])
        else:
            actions.extend([
                '持續監控融資維持率',
                '保持適度現金部位',
                '等待更好進場時機'
            ])
        
        return actions
    
    def _print_monitoring_results(self, result: dict):
        """打印監控結果"""
        print(f"\n{'='*70}")
        print(f"🎯 VIXTWN 融資維持率監控結果")
        print(f"{'='*70}")
        
        if result.get('status') != 'SUCCESS':
            print(f"❌ 監控失敗: {result.get('message', '未知錯誤')}")
            return
        
        print(f"📅 監控日期: {result.get('monitor_date')}")
        print(f"📊 監控期間: {result.get('monitoring_period')} 天")
        print(f"📈 數據點數: {result.get('data_points')} 個")
        
        # 當前狀況
        current_status = result.get('summary', {}).get('current_status', {})
        print(f"\n📊 當前狀況:")
        print(f"   融資維持率: {current_status.get('margin_ratio', 0):.2f}%")
        print(f"   市場情緒: {current_status.get('sentiment', '未知')}")
        print(f"   投資信號: {current_status.get('investment_signal', '未知')}")
        print(f"   風險等級: {current_status.get('risk_level', '未知')}")
        
        # 分析摘要
        summary = result.get('summary', {})
        print(f"\n📈 分析摘要:")
        print(f"   趨勢方向: {summary.get('trend_direction', '未知')}")
        print(f"   風險評估: {summary.get('risk_level', '未知')}")
        print(f"   警示數量: {summary.get('alert_count', 0)}")
        print(f"   關鍵警示: {summary.get('critical_alerts', 0)}")
        
        # 投資建議
        recommendation = summary.get('recommendation')
        if recommendation:
            print(f"\n💡 投資建議: {recommendation}")
        
        # 警示詳情
        alerts = result.get('alerts', {}).get('alerts', [])
        if alerts:
            print(f"\n🚨 警示詳情:")
            for i, alert in enumerate(alerts[:3], 1):  # 顯示前3個警示
                level_icon = {'CRITICAL': '🔴', 'WARNING': '🟡', 'INFO': '🟢'}.get(alert['level'], '📊')
                print(f"   {i}. {level_icon} {alert['title']}")
                print(f"      {alert['message']}")
                print(f"      建議: {alert['action']}")
        
        print(f"{'='*70}")
    
    def _print_comprehensive_results(self, result: dict):
        """打印綜合分析結果"""
        print(f"\n{'='*70}")
        print(f"📊 VIXTWN 綜合融資維持率分析報告")
        print(f"{'='*70}")
        
        summary = result.get('data_summary', {})
        alerts = result.get('alerts', {})
        
        print(f"📅 分析期間: {result.get('analysis_period')}")
        print(f"📊 總天數: {result.get('total_days')}")
        print(f"📈 當前融資維持率: {summary.get('current_ratio', 0):.2f}%")
        print(f"📊 期間平均: {summary.get('average_ratio', 0):.2f}%")
        print(f"📉 期間最低: {summary.get('min_ratio', 0):.2f}%")
        print(f"📈 期間最高: {summary.get('max_ratio', 0):.2f}%")
        
        # 投資建議
        recommendations = result.get('investment_recommendations', [])
        if recommendations:
            print(f"\n💡 投資建議:")
            for rec in recommendations:
                priority_icon = {'HIGH': '🔴', 'MEDIUM': '🟡', 'LOW': '🟢'}.get(rec['priority'], '📊')
                print(f"   {priority_icon} {rec['title']}")
                print(f"      {rec['rationale']}")
                print(f"      建議配置: {rec['suggested_allocation']}")
        
        # 檔案位置
        if result.get('chart_path'):
            print(f"\n📊 圖表: {result['chart_path']}")
        if result.get('report_path'):
            print(f"📋 報告: {result['report_path']}")
        
        print(f"{'='*70}")
    
    def _print_opportunity_analysis(self, result: dict):
        """打印機會分析結果"""
        print(f"\n{'='*60}")
        print(f"🔍 VIXTWN 市場機會分析")
        print(f"{'='*60}")
        
        print(f"📅 分析日期: {result.get('check_date')}")
        print(f"📊 當前融資維持率: {result.get('current_ratio', 0):.2f}%")
        print(f"😱 市場情緒: {result.get('market_sentiment')}")
        print(f"⚠️ 風險等級: {result.get('risk_level')}")
        
        opportunities = result.get('opportunities', [])
        if opportunities:
            print(f"\n🎯 發現 {len(opportunities)} 個投資機會:")
            for i, opp in enumerate(opportunities, 1):
                priority_icon = {'CRITICAL': '🔴', 'HIGH': '🟠', 'MEDIUM': '🟡', 'LOW': '🟢'}.get(opp['priority'], '📊')
                print(f"\n   {i}. {priority_icon} {opp['title']}")
                print(f"      📊 {opp['description']}")
                print(f"      💡 建議: {opp['action']}")
                print(f"      📈 預期報酬: {opp['expected_return']}")
                print(f"      ⏰ 時間框架: {opp['timeframe']}")
                print(f"      🎯 信心度: {opp['confidence']}")
        else:
            print(f"\n📊 目前無明顯投資機會")
        
        print(f"\n🎯 總體建議: {result.get('overall_recommendation')}")
        print(f"{'='*60}")
    
    def _print_weekly_report(self, report: dict):
        """打印週報"""
        print(f"\n{'='*60}")
        print(f"📋 VIXTWN 週報")
        print(f"{'='*60}")
        
        print(f"📅 報告日期: {report.get('report_date')}")
        print(f"📊 報告期間: {report.get('period')}")
        
        week_summary = report.get('week_summary', {})
        if week_summary:
            print(f"\n📊 本週摘要:")
            print(f"   起始融資維持率: {week_summary.get('start_ratio', 0):.2f}%")
            print(f"   結束融資維持率: {week_summary.get('end_ratio', 0):.2f}%")
            print(f"   週變化: {week_summary.get('week_change', 0):+.2f}% ({week_summary.get('week_change_pct', 0):+.2f}%)")
            print(f"   週平均: {week_summary.get('avg_ratio', 0):.2f}%")
            print(f"   波動率: {week_summary.get('volatility', 0):.2f}%")
        
        outlook = report.get('outlook', {})
        if outlook:
            print(f"\n🔮 市場展望:")
            print(f"   {outlook.get('outlook')}: {outlook.get('reasoning')}")
            print(f"   實現概率: {outlook.get('probability')}")
        
        actions = report.get('action_items', [])
        if actions:
            print(f"\n📝 行動項目:")
            for action in actions:
                print(f"   • {action}")
        
        if report.get('report_file'):
            print(f"\n📁 詳細報告: {report['report_file']}")
        
        print(f"{'='*60}")


def main():
    """主程式入口"""
    parser = argparse.ArgumentParser(description='VIXTWN 融資維持率監控系統')
    
    # 基本參數
    parser.add_argument('--data-dir', default='data', help='數據目錄')
    parser.add_argument('--api-token', help='FinMind API token (或從環境變數FINMIND_TOKEN讀取)')
    parser.add_argument('--debug', action='store_true', help='啟用除錯模式')
    
    # 功能選擇
    parser.add_argument('--collect', action='store_true', help='收集數據')
    parser.add_argument('--analyze', action='store_true', help='執行分析')
    parser.add_argument('--monitor', action='store_true', help='執行監控')
    parser.add_argument('--opportunities', action='store_true', help='檢查機會')
    parser.add_argument('--weekly-report', action='store_true', help='生成週報')
    
    # 日期參數
    parser.add_argument('--start-date', help='起始日期 (YYYY-MM-DD)')
    parser.add_argument('--end-date', help='結束日期 (YYYY-MM-DD)')
    parser.add_argument('--days', type=int, default=30, help='監控天數')
    parser.add_argument('--missing-only', action='store_true', help='只收集缺失數據')
    
    # 警示參數
    parser.add_argument('--alert-threshold', type=float, default=140, help='警示閾值')
    
    args = parser.parse_args()
    
    # 設定日誌
    log_level = logging.DEBUG if args.debug else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 初始化系統
    api_token = os.getenv('FINMIND_TOKEN') or os.getenv('FINMIND_API_TOKEN') or os.getenv('FINDMIND_GMAIL_TOKEN') or args.api_token
    system = VIXTWNMarginRatioSystem(
        data_dir=args.data_dir,
        api_token=api_token
    )
    
    # 如果沒有指定任何功能，預設執行監控
    if not any([args.collect, args.analyze, args.monitor, args.opportunities, args.weekly_report]):
        args.monitor = True
    
    # 執行功能
    try:
        if args.collect:
            if not args.start_date or not args.end_date:
                print("❌ 收集數據需要指定 --start-date 和 --end-date")
                sys.exit(1)
            
            print(f"🔄 執行數據收集...")
            result = system.collect_data_with_margin_ratio(
                args.start_date, args.end_date, args.missing_only
            )
            print(f"✅ 數據收集完成")
        
        if args.analyze:
            if not args.start_date or not args.end_date:
                # 預設分析最近30天
                end_date = datetime.now()
                start_date = end_date - timedelta(days=30)
                args.start_date = start_date.strftime('%Y-%m-%d')
                args.end_date = end_date.strftime('%Y-%m-%d')
                print(f"ℹ️ 使用預設分析期間: {args.start_date} 至 {args.end_date}")
            
            print(f"📊 執行綜合分析...")
            result = system.run_comprehensive_analysis(args.start_date, args.end_date)
        
        if args.monitor:
            print(f"🎯 執行每日監控...")
            result = system.run_daily_monitoring(args.days, args.alert_threshold)
        
        if args.opportunities:
            print(f"🔍 檢查投資機會...")
            result = system.check_market_opportunities(args.days)
        
        if args.weekly_report:
            print(f"📋 生成週報...")
            result = system.generate_weekly_report()
        
        print(f"\n🎉 所有任務執行完成！")
        
    except KeyboardInterrupt:
        print(f"\n⏹️ 用戶中斷執行")
    except Exception as e:
        logging.error(f"❌ 執行過程中發生錯誤: {str(e)}")
        if args.debug:
            raise
        sys.exit(1)


if __name__ == "__main__":
    main()