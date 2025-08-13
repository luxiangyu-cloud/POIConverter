# 代码提交自动化脚本使用说明

## 功能描述
这个脚本会自动完成以下操作：
1. 从 `Production_SessionLaunchPOI_TopErrors.json` 文件中提取所有 `payload.code` 值
2. 克隆 icaclient 仓库到本地（优先使用SSH，备用HTTP）
3. 创建新分支 `feature-XASUP-7407-YYYYMMDD-HHMM`（时间精确到分钟）
4. 在代码库中搜索包含这些 payload.code 的文件
5. 在找到的代码行下方添加空白行
6. 提交更改并推送到远程分支

## 准备工作

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 配置认证信息
复制 `.env.example` 为 `.env` 并配置认证信息：

#### 方式1: Personal Access Token (推荐)
1. 访问 https://code.citrite.net/plugins/servlet/access-tokens/manage
2. 创建新的Personal Access Token，权限选择 "Repository read" 和 "Repository write"
3. 在 `.env` 文件中设置：
```env
CITRIX_CODE_TOKEN=你的Token
```

#### 方式2: 用户名密码
在 `.env` 文件中设置：
```env
CITRIX_CODE_USERNAME=你的用户名
CITRIX_CODE_PASSWORD=你的密码
```

### 3. SSH配置（推荐）
SSH克隆更稳定，避免OAuth问题：

#### 生成SSH密钥
```bash
ssh-keygen -t rsa -b 4096 -C "your.email@citrix.com"
```

#### 添加SSH密钥到Citrix Code
1. 复制公钥内容：`cat ~/.ssh/id_rsa.pub`
2. 访问 https://code.citrite.net → Settings → SSH Keys
3. 添加公钥

#### 测试SSH连接
```bash
ssh -T git@code.citrite.net
```

## 使用步骤

### 运行脚本
```bash
python code_submitter.py
```

## 脚本输出说明
- ✅ 表示操作成功
- ❌ 表示操作失败
- 🔄 表示正在执行
- ⚠️ 表示警告信息
- 📄 表示找到文件
- ➕ 表示添加空行

## 故障排除

### 克隆失败
1. **检查网络连接**：确保能访问 https://code.citrite.net
2. **检查VPN状态**：确保连接到公司网络
3. **验证SSH配置**：运行 `ssh -T git@code.citrite.net`
4. **检查Token权限**：确保Token有仓库读写权限

### 常见错误
- `Permission denied (publickey)`: SSH密钥未正确配置
- `Authentication failed`: 用户名密码或Token错误
- `Repository not found`: 仓库URL或权限问题

## 脚本特性
- 自动尝试多种克隆方式（SSH优先，HTTP备用）
- 详细的日志记录（保存到 `code_submitter.log`）
- 智能分支命名（包含时间戳）
- 安全的认证信息处理
- 完整的错误处理和诊断信息
