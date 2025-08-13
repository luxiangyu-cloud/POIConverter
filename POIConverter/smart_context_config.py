#!/usr/bin/env python3
"""
智能上下文配置文件 - 可以根据项目需求调整参数
"""

# 上下文大小配置
CONTEXT_CONFIG = {
    # 基础配置
    'min_lines': 10,     # 最少行数
    'max_lines': 50,     # 最多行数  
    'default_lines': 20, # 默认行数
    
    # 复杂度评分权重
    'complexity_weights': {
        'parentheses_3plus': 10,    # 3个或更多括号
        'parentheses_2': 5,         # 2个括号
        'long_line_120plus': 8,     # 超长行(120+字符)
        'long_line_80plus': 4,      # 长行(80+字符)
        'complex_pattern': 6,       # 复杂模式匹配
        'context_complexity': 1,    # 上下文复杂度系数
    },
    
    # 复杂度阈值
    'complexity_thresholds': {
        'high': 25,        # 高复杂度阈值 -> +15行
        'medium_high': 15, # 中高复杂度阈值 -> +10行
        'medium': 8,       # 中等复杂度阈值 -> +5行
        'low': 3,          # 低复杂度阈值 -> 标准行数
        # 其他情况 -> -5行
    },
    
    # 复杂模式列表
    'complex_patterns': [
        'SendSessionLaunchTelemetryEvent',
        'CtxAnalyticsSendLaunchTelemReportStatus', 
        'if.*&&.*||',
        'for.*while',
        'switch.*case',
    ],
    
    # 行重要性评分权重
    'line_importance_weights': {
        'distance_factor': 5,      # 距离因子权重
        'function_def': 8,         # 函数定义权重
        'control_structure': 6,    # 控制结构权重
        'error_handling': 7,       # 错误处理权重
        'variable_assignment': 4,  # 变量赋值权重
        'function_call': 3,        # 函数调用权重
        'comment': 2,              # 注释权重
        'empty_line_penalty': -2,  # 空行惩罚
    },
    
    # 上下文复杂度评分权重
    'context_complexity_weights': {
        'control_structures': 2,   # 控制结构权重
        'function_calls': 1,       # 函数调用权重
        'complex_expressions': 1,  # 复杂表达式权重
        'preprocessor': 1,         # 预处理指令权重
        'max_complexity': 10,      # 最大复杂度限制
    },
    
    # 文件类型特定配置
    'file_type_adjustments': {
        '.h': {
            'min_lines': 8,    # 头文件通常较简单
            'default_lines': 15,
            'max_lines': 30,
        },
        '.c': {
            'min_lines': 10,   # C文件标准配置
            'default_lines': 20,
            'max_lines': 50,
        },
        '.cpp': {
            'min_lines': 12,   # C++文件可能更复杂
            'default_lines': 25,
            'max_lines': 60,
        },
    }
}

def get_config_for_file(file_path):
    """根据文件类型获取配置"""
    import os
    
    if not file_path:
        return CONTEXT_CONFIG
    
    file_ext = os.path.splitext(file_path)[1].lower()
    
    if file_ext in CONTEXT_CONFIG['file_type_adjustments']:
        # 创建文件类型特定的配置
        config = CONTEXT_CONFIG.copy()
        adjustments = CONTEXT_CONFIG['file_type_adjustments'][file_ext]
        
        # 更新基础配置
        config.update(adjustments)
        
        return config
    
    return CONTEXT_CONFIG

def explain_config():
    """解释配置参数的含义"""
    print("📋 智能上下文配置说明\n")
    
    print("🔧 基础配置:")
    print("   min_lines: 无论代码多简单，至少保留的行数")
    print("   max_lines: 无论代码多复杂，最多使用的行数")
    print("   default_lines: 标准复杂度代码使用的行数\n")
    
    print("⚖️ 复杂度评分权重:")
    print("   parentheses_3plus: 多重嵌套函数调用的权重")
    print("   long_line_120plus: 超长代码行的权重")
    print("   complex_pattern: 复杂模式匹配的权重\n")
    
    print("📊 复杂度阈值:")
    print("   high (≥25): 高复杂度，增加15行上下文")
    print("   medium_high (≥15): 中高复杂度，增加10行上下文")
    print("   medium (≥8): 中等复杂度，增加5行上下文")
    print("   low (≥3): 低复杂度，使用标准行数")
    print("   很低 (<3): 极简代码，减少5行上下文\n")
    
    print("📁 文件类型调整:")
    print("   .h 文件: 头文件通常较简单，使用较少上下文")
    print("   .c 文件: 标准C文件配置")
    print("   .cpp 文件: C++文件可能更复杂，使用更多上下文")

if __name__ == "__main__":
    explain_config()
    
    print("\n🧪 测试不同文件类型的配置:")
    
    test_files = ['code.h', 'engine.c', 'manager.cpp', 'unknown.txt']
    
    for file in test_files:
        config = get_config_for_file(file)
        print(f"   {file}: {config['min_lines']}-{config['default_lines']}-{config['max_lines']} 行")
