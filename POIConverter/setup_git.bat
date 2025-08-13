# Git Configuration Setup Script
# 在运行主脚本之前，请确保Git配置正确

# 设置Git用户信息（请根据实际情况修改）
git config --global user.name "Your Name"
git config --global user.email "your.email@citrix.com"

# 设置Git凭据存储（可选）
git config --global credential.helper store

# 设置默认编辑器
git config --global core.editor "code --wait"

# 设置换行符处理
git config --global core.autocrlf true

echo "Git configuration completed. Please verify your settings with:"
echo "git config --global --list"
