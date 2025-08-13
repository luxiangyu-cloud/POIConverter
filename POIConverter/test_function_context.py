#!/usr/bin/env python3
"""
测试真正智能的函数级上下文选择
"""

class FunctionContextTester:
    def __init__(self):
        self.logger = self._create_mock_logger()
    
    def _create_mock_logger(self):
        class MockLogger:
            def info(self, msg): print(f"ℹ️  {msg}")
            def warning(self, msg): print(f"⚠️  {msg}")
        return MockLogger()
    
    def _find_function_start(self, before_lines):
        """向前查找函数开始位置"""
        for i in range(len(before_lines) - 1, -1, -1):
            line = before_lines[i].strip()
            
            # 查找函数定义模式
            if self._is_function_definition(line, i, before_lines):
                return i
            
            # 如果遇到另一个函数的结束（右大括号），停止查找
            if line == '}' and self._is_function_end(i, before_lines):
                break
        
        return None
    
    def _find_function_end(self, after_lines):
        """向后查找函数结束位置"""
        brace_count = 0
        found_opening_brace = False
        
        for i, line in enumerate(after_lines):
            line_stripped = line.strip()
            
            # 计算大括号平衡
            for char in line_stripped:
                if char == '{':
                    brace_count += 1
                    found_opening_brace = True
                elif char == '}':
                    brace_count -= 1
                    
                    # 如果找到了开始的大括号，且现在平衡了，说明函数结束
                    if found_opening_brace and brace_count == 0:
                        return i
        
        return None
    
    def _is_function_definition(self, line, index, before_lines):
        """判断是否是函数定义"""
        import re
        
        # 基本函数定义模式
        function_patterns = [
            r'\b(?:static\s+)?(?:void|int|bool|char|float|double|\w+\*?)\s+\w+\s*\(',  # 返回类型 函数名(
            r'\b\w+\s+\w+\s*\(',  # 简单的 类型 函数名(
            r'\b\w+\s*\*\s*\w+\s*\(',  # 指针返回类型
        ]
        
        for pattern in function_patterns:
            if re.search(pattern, line):
                return True
        
        return False
    
    def _is_function_end(self, index, before_lines):
        """判断是否是函数结束的右大括号"""
        # 简单启发式：如果前面有对应的左大括号，可能是函数结束
        brace_count = 0
        for i in range(index, -1, -1):
            line = before_lines[i]
            brace_count += line.count('}') - line.count('{')
            if brace_count > 0:
                return True
        return False
    
    def _extract_function_name(self, function_lines):
        """从函数定义中提取函数名"""
        import re
        
        for line in function_lines[:5]:  # 只检查前5行
            # 匹配函数名模式
            match = re.search(r'\b(\w+)\s*\(', line)
            if match:
                return match.group(1)
        
        return None
    
    def _extract_function_context(self, before_lines, after_lines, target_line):
        """提取完整的函数上下文"""
        result = {
            'found_complete_function': False,
            'function_name': None,
            'before': [],
            'after': []
        }
        
        # 向前查找函数开始
        function_start = self._find_function_start(before_lines)
        if function_start is None:
            return result
        
        # 向后查找函数结束
        function_end = self._find_function_end(after_lines)
        if function_end is None:
            return result
        
        # 提取函数名
        function_name = self._extract_function_name(before_lines[function_start:])
        
        # 检查函数大小是否合理（避免包含巨大函数）
        total_function_lines = (len(before_lines) - function_start) + 1 + function_end
        max_function_lines = 100  # 最大函数行数限制
        
        if total_function_lines <= max_function_lines:
            result.update({
                'found_complete_function': True,
                'function_name': function_name or 'unknown_function',
                'before': before_lines[function_start:],
                'after': after_lines[:function_end + 1]
            })
        else:
            # 函数太大，使用部分函数上下文
            result.update({
                'found_complete_function': True,
                'function_name': f'{function_name or "large_function"}(部分)',
                'before': before_lines[max(-50, function_start):],  # 最多取50行
                'after': after_lines[:min(50, function_end + 1)]    # 最多取50行
            })
        
        return result

def test_function_context_extraction():
    tester = FunctionContextTester()
    
    print("🧪 测试函数级智能上下文提取\n")
    
    # 测试用例1：标准函数
    before_lines_1 = [
        '// Previous function end',
        '}',
        '',
        '// Function documentation',
        'static int ProcessEngineLoad(EngineContext* ctx) {',
        '    if (!ctx) {',
        '        return -1;',
        '    }',
        '    // Load engine components',
        '    for (int i = 0; i < ctx->componentCount; i++) {'
    ]
    
    after_lines_1 = [
        '        if (!loadComponent(ctx->components[i])) {',
        '            // This is our target line area',
        '        }',
        '    }',
        '    return 0;',
        '}',
        '',
        '// Next function starts here',
        'void CleanupEngine() {'
    ]
    
    target_line_1 = 'SendSessionLaunchTelemetryEvent(...);'
    
    print("📝 测试用例1 - 标准函数:")
    print(f"目标行: {target_line_1}")
    result1 = tester._extract_function_context(before_lines_1, after_lines_1, target_line_1)
    
    if result1['found_complete_function']:
        print(f"✅ 找到完整函数: {result1['function_name']}")
        print(f"   函数上下文: 前{len(result1['before'])}行, 后{len(result1['after'])}行")
        print(f"   总计: {len(result1['before']) + len(result1['after'])}行")
    else:
        print("❌ 未找到完整函数")
    print()
    
    # 测试用例2：大型函数（部分截取）
    before_lines_2 = ['// Large function'] + [f'    line_{i};' for i in range(80)]
    before_lines_2.insert(1, 'int LargeFunction(void* param) {')
    
    after_lines_2 = [f'    more_line_{i};' for i in range(50)] + ['}', '// End of large function']
    
    target_line_2 = 'ComplexTelemetryCall(...);'
    
    print("📝 测试用例2 - 大型函数:")
    print(f"目标行: {target_line_2}")
    result2 = tester._extract_function_context(before_lines_2, after_lines_2, target_line_2)
    
    if result2['found_complete_function']:
        print(f"✅ 找到函数: {result2['function_name']}")
        print(f"   函数上下文: 前{len(result2['before'])}行, 后{len(result2['after'])}行")
        print(f"   总计: {len(result2['before']) + len(result2['after'])}行")
    else:
        print("❌ 未找到完整函数")
    print()
    
    # 测试用例3：无法找到完整函数
    before_lines_3 = [
        '// Some random code',
        'int x = 5;',
        'process_data(x);'
    ]
    
    after_lines_3 = [
        'continue_processing();',
        '// More code',
    ]
    
    target_line_3 = 'SimpleCall();'
    
    print("📝 测试用例3 - 无法找到完整函数:")
    print(f"目标行: {target_line_3}")
    result3 = tester._extract_function_context(before_lines_3, after_lines_3, target_line_3)
    
    if result3['found_complete_function']:
        print(f"✅ 找到函数: {result3['function_name']}")
    else:
        print("❌ 未找到完整函数，将回退到行级智能选择")
    print()
    
    print("="*60)
    print("🎯 函数级智能上下文的优势:")
    print()
    print("1. 📋 提供完整的函数上下文")
    print("   • AI可以理解完整的函数逻辑")
    print("   • 包含函数参数、局部变量、返回逻辑")
    print("   • 避免重要上下文被截断")
    print()
    print("2. 🎯 语义完整性")
    print("   • 保持代码块的语义完整")
    print("   • 函数边界明确，不会混淆")
    print("   • 更好的代码结构理解")
    print()
    print("3. 🔧 自适应大小")
    print("   • 小函数：包含完整函数")
    print("   • 大函数：智能截取重要部分")
    print("   • 无函数：回退到行级选择")
    print()
    print("4. ⚡ 优化效果")
    print("   • 简单函数：可能减少上下文")
    print("   • 复杂函数：提供足够信息")
    print("   • 整体提高AI分析准确性")

if __name__ == "__main__":
    test_function_context_extraction()
