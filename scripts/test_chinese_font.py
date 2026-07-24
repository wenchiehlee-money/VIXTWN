#!/usr/bin/env python3
"""
測試和修復中文字體顯示問題
"""

import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from pathlib import Path

def test_chinese_fonts():
    """測試中文字體顯示"""
    
    print("🔤 測試中文字體顯示")
    print("=" * 50)
    
    # 獲取所有可用字體
    available_fonts = [f.name for f in fm.fontManager.ttflist]
    
    # 常用中文字體列表
    chinese_fonts = [
        'Microsoft JhengHei',    # 微軟正黑體 (Windows 繁體)
        'Microsoft YaHei',       # 微軟雅黑體 (Windows 簡體)
        'SimHei',                # 黑體 (Windows)
        'PingFang TC',           # 蘋果繁體中文 (macOS)
        'Heiti TC',              # 黑體繁體中文 (macOS)
        'STHeiti',               # 華文黑體 (macOS)
        'WenQuanYi Micro Hei',   # 文泉驛微米黑 (Linux)
        'Noto Sans CJK TC',      # Google Noto (Linux)
        'Droid Sans Fallback',   # Android 字體
        'Arial Unicode MS',      # Unicode 字體
    ]
    
    print(f"📋 系統可用字體總數: {len(available_fonts)}")
    
    # 檢查哪些中文字體可用
    available_chinese = []
    for font in chinese_fonts:
        if font in available_fonts:
            available_chinese.append(font)
            print(f"✅ 找到中文字體: {font}")
        else:
            print(f"❌ 未找到字體: {font}")
    
    if not available_chinese:
        print(f"⚠️ 警告: 未找到任何推薦的中文字體")
        
        # 搜尋可能的中文字體
        possible_chinese = []
        for font in available_fonts:
            if any(keyword in font.lower() for keyword in ['chinese', 'cjk', 'han', 'hei', 'ming', 'kai']):
                possible_chinese.append(font)
        
        if possible_chinese:
            print(f"🔍 找到可能的中文字體:")
            for font in possible_chinese[:10]:  # 只顯示前10個
                print(f"   {font}")
            available_chinese = possible_chinese[:3]  # 使用前3個
        else:
            print(f"❌ 系統中沒有中文字體")
            return False
    
    # 測試最佳字體
    best_font = available_chinese[0]
    print(f"\n🎯 使用字體: {best_font}")
    
    try:
        # 設定字體
        plt.rcParams['font.sans-serif'] = [best_font] + available_chinese
        plt.rcParams['axes.unicode_minus'] = False
        
        # 創建測試圖表
        fig, ax = plt.subplots(figsize=(10, 6))
        
        # 測試文字
        test_texts = [
            "VIXTWN 大盤融資維持率分析",
            "融資維持率 (%)",
            "恐慌線 120%",
            "危險線 130%", 
            "警戒線 140%",
            "恐慌區域",
            "危險區域",
            "警戒區域",
            "納入計算股票數"
        ]
        
        # 繪製測試文字
        for i, text in enumerate(test_texts):
            ax.text(0.1, 0.9 - i * 0.1, text, fontsize=12, transform=ax.transAxes)
        
        ax.set_title(f"中文字體測試 - 使用字體: {best_font}", fontsize=14)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis('off')
        
        # 儲存測試圖表
        output_path = Path("data/charts/chinese_font_test.png")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        plt.savefig(output_path, dpi=150, bbox_inches='tight', 
                   facecolor='white', edgecolor='none')
        plt.close()
        
        print(f"✅ 字體測試圖表已生成: {output_path}")
        print(f"📋 請檢查圖表是否正確顯示中文")
        
        return True, best_font
        
    except Exception as e:
        print(f"❌ 字體測試失敗: {e}")
        return False, None

def create_font_config():
    """創建字體配置檔案"""
    
    success, best_font = test_chinese_fonts()
    
    if success:
        config_content = f'''
# VIXTWN 中文字體配置
# 請將此配置加入到你的程式中

import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

# 設定中文字體
plt.rcParams['font.sans-serif'] = ['{best_font}', 'Microsoft JhengHei', 'SimHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

print("✅ 中文字體已設定: {best_font}")
'''
        
        config_file = Path("font_config.py")
        with open(config_file, 'w', encoding='utf-8') as f:
            f.write(config_content)
        
        print(f"📁 字體配置檔案已生成: {config_file}")
        
        # 更新建議
        print(f"\n💡 修復建議:")
        print(f"1. 使用字體: {best_font}")
        print(f"2. 在程式開頭加入字體設定")
        print(f"3. 重新生成圖表")
        
        return True
    else:
        print(f"\n❌ 無法修復字體問題")
        print(f"💡 解決方案:")
        print(f"1. 安裝中文字體包")
        print(f"2. 使用英文標籤")
        print(f"3. 檢查系統字體設定")
        return False

if __name__ == "__main__":
    create_font_config()