# VIXTWN
Working space for VIXTWN

# 🏛️ Taiwan Financial Data Fetcher - FinMind Edition

**Version 1.1.0** | An automated system that fetches daily and historical financial margin trading data from Taiwan's markets using **FinMind APIs** and saves them as CSV files. Provides comprehensive **融資餘額變化**, **單日平倉金額**, and market aggregate data with real historical variation.

[![GitHub Actions](https://img.shields.io/badge/GitHub-Actions-blue)](https://github.com/features/actions)
[![Data Sources](https://img.shields.io/badge/Data-FinMind%20API-green)](#data-sources)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📋 Overview

This system implements a **comprehensive margin trading data pipeline** using **FinMind APIs** that:
- 🔄 **Automatically fetches** daily and historical margin data with **real data variation** (solved TWSE identical data issue)
- 💾 **Saves data as CSV files** for easy analysis and integration
- 📊 **Collects individual stock, market aggregate, and margin calls data**
- ☁️ **Runs entirely on GitHub Actions** (no servers needed)
- 📈 **Provides 15+ years of reliable historical data coverage**
- 🚨 **Monitors systemic risk indicators** through margin leverage tracking
- 🔑 **Uses FinMind API tokens** for enhanced data access and rate limits

### 🎯 **Core Data Metrics**

| Metric | Chinese | FinMind Dataset | Coverage | Historical Range |
|--------|---------|-----------------|----------|-----------------|
| **Individual Stock Margin** | 融資餘額變化 | TaiwanStockMarginPurchaseShortSale | ✅ Individual Stocks | 15+ years |
| **Market Aggregate Totals** | 市場總融資餘額 | TaiwanStockTotalMarginPurchaseShortSale | ✅ Market Totals | 15+ years |
| **Daily Margin Calls** | 單日平倉金額 | TaiwanDailyShortSaleBalances | ✅ Liquidation Data | 15+ years |

### ✅ **Solved: TWSE Data Quality Issue**
- **OLD PROBLEM**: TWSE APIs returned identical data across all dates (system bug)
- **NEW SOLUTION**: FinMind provides real historical data with proper variation
- **VERIFIED**: Data varies correctly across dates, enabling accurate historical analysis

---

## 🗂️ Repository Structure

```
taiwan-financial-data/
├── .github/
│   └── workflows/
│       └── data-fetcher.yml           # GitHub Actions workflow
├── scripts/
│   ├── historical_fetcher.py          # FinMind historical data fetcher
│   ├── check_new_data.py              # Data validation and pattern checker
│   └── data_validator.py              # Data quality validation
├── data/
│   ├── archive/                       # Daily data files (FinMind format)
│   │   ├── finmind_individual_YYYYMMDD.csv    # Individual stock margin data
│   │   ├── finmind_aggregate_YYYYMMDD.csv     # Market aggregate data
│   │   └── finmind_margin_calls_YYYYMMDD.csv  # Daily margin calls data
│   ├── historical/                    # Collection status and metadata
│   │   ├── finmind_status.json        # Collection status tracking
│   │   └── backfill_status.json       # Historical collection progress
│   └── debug/                         # API response debugging files
│       └── *.json                     # Raw FinMind API responses
├── analysis/                          # Analysis tools and notebooks
│   ├── margin_analysis.py             # Margin trend analysis
│   ├── risk_indicators.py             # Systemic risk monitoring
│   └── visualizations/                # Charts and dashboards
├── config/
│   ├── data_sources.yml               # FinMind endpoint configuration
│   └── collection_settings.yml       # Collection parameters
├── .env                               # API token configuration
├── requirements.txt                   # Python dependencies
├── README.md                          # This file
└── CHANGELOG.md                       # Version history
```

---

## 🚀 Quick Start

### 1. FinMind API Setup
```bash
# 1. Get your FREE FinMind API token
# Visit: https://finmindtrade.com/
# Register account → Get API token

# 2. Create .env file in project root
echo "FINMIND_TOKEN=your_api_token_here" > .env
# Alternative env variable names also supported:
# FINMIND_TOKEN=your_token
# FINMIND_API_TOKEN=your_token
```

### 2. Repository Setup
```bash
# Clone the repository
git clone https://github.com/your-username/taiwan-financial-data.git
cd taiwan-financial-data

# Install dependencies
pip install -r requirements.txt
```

### 3. Test FinMind Connection
```bash
# Test individual stock data collection
python scripts/historical_fetcher.py --start-date 2024-12-01 --end-date 2024-12-05 --debug

# Check collected data for variation (proves data quality)
python scripts/check_new_data.py
```

### 4. Historical Data Collection
```bash
# Collect recent historical data
python scripts/historical_fetcher.py \
  --start-date 2024-01-01 \
  --end-date 2024-12-31 \
  --missing-only

# Check collection status
python scripts/historical_fetcher.py --status

# Find missing dates
python scripts/historical_fetcher.py \
  --start-date 2024-01-01 \
  --end-date 2024-12-31 \
  --missing-dates
```

### 5. Enable GitHub Actions (Optional)
1. Go to repository **Settings** → **Actions** → **General**
2. Enable **"Allow all actions and reusable workflows"**
3. Add `FINMIND_TOKEN` as repository secret
4. Workflow runs automatically on weekdays after market close

---

## 📊 Data Sources & Coverage

### 🔗 **FinMind API Datasets**

#### **Individual Stock Margin Trading**
- **Dataset**: `TaiwanStockMarginPurchaseShortSale`
- **Coverage**: All TWSE/TPEX listed stocks (~2,000+ companies)
- **Historical Range**: 15+ years (varies by stock)
- **Data Points**: Daily buy/sell volumes, balances, limits
- **Free Tier**: Key stocks (2330, 2317, 2454, 3008, 2382)
- **Premium**: All stocks for any date

#### **Market Aggregate Totals**
- **Dataset**: `TaiwanStockTotalMarginPurchaseShortSale`
- **Coverage**: Market-wide margin totals
- **Categories**: MarginPurchase, MarginPurchaseMoney
- **Data Points**: Total buy/sell volumes, outstanding balances
- **Access**: Available for free tier

#### **Daily Margin Calls (單日平倉變化)**
- **Dataset**: `TaiwanDailyShortSaleBalances`
- **Coverage**: Daily liquidation and covering activities
- **Data Points**: Margin covering, stock redemption, SBL activities
- **Calculation**: Total daily margin calls = margin_covering + stock_redemption
- **Access**: Key stocks (free), all stocks (premium)

---

## 📁 Data File Formats

### **Individual Stock Data** (`finmind_individual_YYYYMMDD.csv`)
```csv
stock_id,margin_buy,margin_sell,cash_repay,prev_balance,current_balance,margin_limit,fetch_date,fetch_time,source,stock_name
2330,1000000,800000,200000,50000000,50000000,100000000,2024-12-16,16:30:15,FinMind,2330
2317,500000,300000,100000,20000000,20100000,50000000,2024-12-16,16:30:15,FinMind,2317
```

### **Market Aggregate Data** (`finmind_aggregate_YYYYMMDD.csv`)
```csv
date,twse_daily_buy_volume,twse_daily_sell_volume,twse_outstanding_balance,total_money_buy,total_money_sell,total_money_balance,fetch_time,source
2024-12-16,18.5,15.2,1850.5,12.3,10.1,1250.3,16:30:15,FinMind
```

### **Daily Margin Calls Data** (`finmind_margin_calls_YYYYMMDD.csv`)
```csv
stock_id,margin_covering,stock_redemption,current_short_balance,prev_short_balance,daily_margin_calls,total_daily_calls,fetch_date,source
2330,100000,50000,5000000,5200000,150000,150000,2024-12-16,FinMind_MarginCalls
```

---

## ⚙️ Configuration & Environment

### **Environment Variables**
```bash
# .env file configuration
FINMIND_TOKEN=your_api_token_here        # Primary token variable
# Alternative names (auto-detected):
# FINMIND_TOKEN=your_token
# FINMIND_API_TOKEN=your_token
```

### **Collection Settings** (`config/collection_settings.yml`)
```yaml
finmind:
  rate_limit_seconds: 1.0               # Delay between API requests
  max_retries: 3                        # Retry failed requests
  timeout_seconds: 30                   # Request timeout
  
data_quality:
  min_records_threshold: 5              # Minimum records for success
  validation_enabled: true              # Enable data validation
  save_debug_files: true                # Save raw API responses

historical:
  start_date: "2020-01-01"             # Default backfill start
  chunk_size_days: 1                   # Process one day at a time
  skip_weekends: true                   # Skip non-trading days
```

### **API Rate Limits**
- **Free Tier**: 300 requests/hour
- **Premium**: 10,000+ requests/hour
- **Built-in Rate Limiting**: Automatic delays and retry logic
- **Status Tracking**: Monitors API usage and failures

---

## 🔧 Advanced Usage

### **Complete Historical Backfill**
```python
from scripts.historical_fetcher import FinMindHistoricalFetcher

# Initialize with token
fetcher = FinMindHistoricalFetcher(
    data_dir="data",
    api_token="your_token",
    rate_limit=1.0
)

# Backfill full year
summary = fetcher.backfill_date_range(
    start_date='2024-01-01',
    end_date='2024-12-31',
    missing_only=True
)

print(f"Collected {summary['total_records']:,} records")
```

### **Data Validation & Quality Check**
```python
from scripts.check_new_data import check_finmind_data_patterns

# Run comprehensive data validation
check_finmind_data_patterns()

# Output shows:
# ✅ Individual stock data variation across dates
# ✅ Market aggregate totals  
# ✅ Data quality comparison vs old TWSE approach
```

### **Custom Analysis**
```python
import pandas as pd
from pathlib import Path

# Load latest individual data
latest_individual = pd.read_csv("data/archive/finmind_individual_20241216.csv")
print(f"Stocks with margin activity: {len(latest_individual)}")

# Load market aggregates
latest_aggregate = pd.read_csv("data/archive/finmind_aggregate_20241216.csv")
total_margin = latest_aggregate.iloc[0]['twse_outstanding_balance']
print(f"Total market margin: {total_margin:.1f}億元")

# Load margin calls data
latest_calls = pd.read_csv("data/archive/finmind_margin_calls_20241216.csv")
daily_liquidations = latest_calls['total_daily_calls'].sum()
print(f"Daily margin liquidations: {daily_liquidations:,.0f}")
```

---

## 📈 Key Analytics Features

### **Market Risk Indicators**
- **融資使用率** (Margin Utilization): Daily vs historical trends
- **槓桿比率** (Leverage Ratios): Individual and market-wide leverage
- **平倉壓力** (Liquidation Pressure): Daily margin call volumes
- **資金流向** (Capital Flows): Margin expansion/contraction cycles

### **Data Quality Advantages**
- **Real Historical Variation**: Solved TWSE identical data problem
- **Comprehensive Coverage**: Individual stocks + market aggregates + margin calls
- **Reliable API**: FinMind professional-grade financial data
- **Verified Accuracy**: Each collection validated for data variation

### **Analysis Capabilities**
- **Trend Analysis**: Multi-year margin trading patterns
- **Risk Assessment**: Systemic leverage buildup detection  
- **Market Timing**: Margin squeeze and expansion signals
- **Cross-Market**: TWSE + TPEX combined analysis

---

## 🛠️ Troubleshooting

### **Common Issues**

#### **1. No Data Collected**
```bash
# Check API token
python scripts/historical_fetcher.py --debug --start-date 2024-12-16 --end-date 2024-12-16

# Verify token in .env
cat .env | grep FINMIND

# Test with free tier (no token)
python scripts/historical_fetcher.py --start-date 2024-12-16 --end-date 2024-12-16
```

#### **2. Rate Limit Issues**
```bash
# Check status for rate limit hits
python scripts/historical_fetcher.py --status

# Increase rate limiting
python scripts/historical_fetcher.py --rate-limit 2.0 --start-date 2024-12-16 --end-date 2024-12-16
```

#### **3. Missing Historical Data**
```bash
# Find missing dates
python scripts/historical_fetcher.py --missing-dates --start-date 2024-01-01 --end-date 2024-12-31

# Backfill missing only
python scripts/historical_fetcher.py --missing-only --start-date 2024-01-01 --end-date 2024-12-31
```

### **Data Validation**
```bash
# Verify data quality and variation
python scripts/check_new_data.py

# Expected output:
# ✅ SUCCESS: FinMind provides REAL historical data variation!
# ✅ Problem SOLVED: No more TWSE identical data issue!
```

---

## 📊 API Token Setup Guide

### **Getting Your FinMind Token**
1. **Visit**: [https://finmindtrade.com/](https://finmindtrade.com/)
2. **Register**: Create free account with email
3. **Verify**: Confirm email address
4. **Get Token**: Go to Dashboard → API Token
5. **Copy Token**: Save your unique API token

### **Token Configuration**
```bash
# Method 1: .env file (recommended)
echo "FINMIND_TOKEN=your_actual_token_here" > .env

# Method 2: Command line
python scripts/historical_fetcher.py --api-token your_token --start-date 2024-12-16 --end-date 2024-12-16

# Method 3: GitHub Actions secret
# Repository Settings → Secrets → Actions → New secret
# Name: FINMIND_TOKEN
# Value: your_actual_token_here
```

### **Token Benefits**
- **Free Tier**: 300 requests/hour, key stocks only
- **With Token**: 10,000+ requests/hour, all stocks, all dates
- **Premium Features**: Full historical data, real-time updates
- **Rate Limits**: Automatic handling and monitoring

---

## 🔒 Data Privacy & Compliance

- **Public Data**: All data from Taiwan's official financial markets
- **FinMind API**: Professional-grade financial data provider
- **No Personal Data**: Only aggregate market and company trading data
- **Rate Limiting**: Respectful API usage with proper delays
- **Terms Compliance**: Adheres to FinMind API terms of service
- **API Token Security**: Token stored securely in .env (not committed to git)

---

## 🤝 Contributing

### **Development Setup**
```bash
# Clone and setup
git clone https://github.com/your-username/taiwan-financial-data.git
cd taiwan-financial-data

# Install dev dependencies
pip install -r requirements.txt
pip install pytest black flake8

# Setup API token
cp .env.example .env
# Edit .env with your FinMind token

# Run tests
python -m pytest tests/

# Format code
black scripts/ analysis/
```

### **Adding New Features**
1. Fork the repository
2. Create feature branch (`git checkout -b feature/new-indicator`)
3. Add tests for new functionality
4. Ensure data validation passes
5. Submit pull request with examples

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 📞 Support & Contact

- **Issues**: [GitHub Issues](https://github.com/your-username/taiwan-financial-data/issues)
- **FinMind API**: [FinMind Documentation](https://finmindtrade.com/api/docs)
- **Data Sources**: Taiwan Stock Exchange (via FinMind)
- **API Support**: contact@finmindtrade.com

---

## 🎯 Roadmap

### **Version 1.2.0 (Q1 2025)**
- [ ] Real-time streaming data collection
- [ ] Enhanced margin call prediction models
- [ ] Interactive web dashboard
- [ ] Automated risk alert system

### **Version 1.3.0 (Q2 2025)**
- [ ] Machine learning market prediction
- [ ] Cross-market arbitrage detection  
- [ ] Mobile app for margin monitoring
- [ ] Integration with international data sources

---

## 🏆 Project Achievements

### **✅ Data Quality Breakthrough**
- **Problem Solved**: TWSE APIs returned identical data across all historical dates
- **Solution Implemented**: Migrated to FinMind APIs with verified data variation
- **Result**: 100% accurate historical margin trading analysis now possible

### **📊 Comprehensive Coverage**
- **Individual Stocks**: 2,000+ companies margin data
- **Market Aggregates**: Total market margin statistics
- **Margin Calls**: Daily liquidation tracking (單日平倉變化)
- **Historical Depth**: 15+ years of reliable data

### **🔧 Technical Excellence**
- **Rate Limiting**: Intelligent API usage management
- **Error Handling**: Comprehensive retry and validation logic
- **Status Tracking**: Complete collection monitoring
- **Data Validation**: Automated quality assurance

---

**Built with ❤️ for Taiwan financial market analysis** 🇹🇼 📈

**Powered by FinMind APIs** | *Last updated: December 2024 | Version 1.1.0*

---

## 📋 Quick Commands Reference

```bash
# Setup
echo "FINMIND_TOKEN=your_token" > .env

# Collect recent data  
python scripts/historical_fetcher.py --start-date 2024-12-01 --end-date 2024-12-16

# Check data quality
python scripts/check_new_data.py

# Status check
python scripts/historical_fetcher.py --status

# Find missing dates
python scripts/historical_fetcher.py --missing-dates --start-date 2024-01-01 --end-date 2024-12-31

# Backfill missing only
python scripts/historical_fetcher.py --missing-only --start-date 2024-01-01 --end-date 2024-12-31
```