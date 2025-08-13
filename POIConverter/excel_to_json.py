import pandas as pd
import json
import os

def excel_to_json(excel_file, json_file=None):
    """
    将Excel文件转换为JSON文件
    
    参数:
    excel_file: Excel文件路径
    json_file: 输出的JSON文件路径(可选，默认与Excel文件同名)
    """
    
    # 如果没有指定JSON文件名，则使用Excel文件名
    if json_file is None:
        base_name = os.path.splitext(excel_file)[0]
        json_file = f"{base_name}.json"
    
    try:
        print(f"正在读取Excel文件: {excel_file}")
        
        # 读取Excel文件
        df = pd.read_excel(excel_file)
        
        print(f"成功读取 {len(df)} 行数据")
        print(f"列名: {list(df.columns)}")
        
        # 处理数据，根据期望的格式重新组织
        formatted_data = []
        
        for _, row in df.iterrows():
            # 跳过空行或标题行
            if pd.isna(row.iloc[0]) or row.iloc[0] == 'payload.component':
                continue
                
            # 根据实际列数据创建格式化的记录
            record = {}
            
            # 假设第一列是component，第二列是code，第三列是message，第四列是count
            if len(df.columns) >= 4:
                record["payload.component"] = str(row.iloc[0]) if not pd.isna(row.iloc[0]) else ""
                record["payload.code"] = str(row.iloc[1]) if not pd.isna(row.iloc[1]) else ""
                record["payload.message"] = str(row.iloc[2]) if not pd.isna(row.iloc[2]) else ""
                try:
                    record["count"] = int(row.iloc[3]) if not pd.isna(row.iloc[3]) else 0
                except (ValueError, TypeError):
                    record["count"] = str(row.iloc[3]) if not pd.isna(row.iloc[3]) else 0
            else:
                # 如果列数不足，使用通用方式
                for i, col in enumerate(df.columns):
                    if not pd.isna(row.iloc[i]):
                        record[f"column_{i}"] = row.iloc[i]
            
            if record:  # 只添加非空记录
                formatted_data.append(record)
        
        # 写入JSON文件
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(formatted_data, f, ensure_ascii=False, indent=4)
        
        print(f"✅ 成功将Excel文件转换为JSON: {json_file}")
        print(f"📊 共转换了 {len(formatted_data)} 条记录")
        
    except FileNotFoundError:
        print(f"❌ 错误: 找不到文件 {excel_file}")
    except Exception as e:
        print(f"❌ 转换过程中发生错误: {e}")

if __name__ == "__main__":
    # Excel文件路径
    excel_path = "Production_SessionLaunchPOI_TopErrors.xlsx"
    
    # 检查文件是否存在
    if not os.path.exists(excel_path):
        print(f"❌ Excel文件不存在: {excel_path}")
        print("请确保文件在当前目录中")
    else:
        # 执行转换
        excel_to_json(excel_path)
