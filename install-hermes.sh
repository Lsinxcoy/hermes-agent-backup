#!/bin/bash
# =============================================================================
# Hermes Agent 快速安装脚本 | Hermes Agent Quick Install Script
# =============================================================================
# 支持: Linux / macOS / Windows WSL
# 前置要求: Python 3.10+, Git
#
# 用法:
#   bash <(curl -fsSL https://raw.githubusercontent.com/Lsinxcoy/hermes-agent-backup/main/install-hermes.sh)
#   或下载后: bash install-hermes.sh
#
# =============================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

HERMES_VERSION="v0.13.0"
REPO_URL="https://github.com/Lsinxcoy/hermes-agent-backup.git"
INSTALL_DIR="${HOME}/.hermes-agent"
PYTHON_MIN_VERSION="3.10"

# =============================================================================
# Helper Functions
# =============================================================================

log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[OK]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

separator() { echo "--------------------------------------------------------------------------------"; }

# =============================================================================
# System Detection
# =============================================================================

detect_os() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        OS_NAME="${NAME}"
    elif [ "$(uname)" == "Darwin" ]; then
        OS_NAME="macOS"
    elif [ "$(uname)" == "Linux" ]; then
        OS_NAME="Linux"
    else
        OS_NAME="Unknown"
    fi
    log_info "检测到操作系统: ${OS_NAME}"
}

# =============================================================================
# Prerequisites Check
# =============================================================================

check_python() {
    log_info "检查 Python 版本..."
    
    if ! command -v python3 &> /dev/null && ! command -v python &> /dev/null; then
        log_error "Python 未安装。请先安装 Python ${PYTHON_MIN_VERSION}+"
        log_error "下载地址: https://www.python.org/downloads/"
        exit 1
    fi
    
    PYTHON_CMD="python3"
    if ! command -v python3 &> /dev/null; then
        PYTHON_CMD="python"
    fi
    
    PYTHON_VERSION=$(${PYTHON_CMD} --version 2>&1 | awk '{print $2}')
    PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d. -f1)
    PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d. -f2)
    
    if [ "${PYTHON_MAJOR}" -lt 3 ] || ([ "${PYTHON_MAJOR}" -eq 3 ] && [ "${PYTHON_MINOR}" -lt 10 ]); then
        log_error "Python 版本过低: ${PYTHON_VERSION}，需要 ${PYTHON_MIN_VERSION}+"
        exit 1
    fi
    
    log_success "Python ${PYTHON_VERSION} ✓"
}

check_git() {
    log_info "检查 Git..."
    if ! command -v git &> /dev/null; then
        log_error "Git 未安装。请先安装 Git"
        log_error "下载地址: https://git-scm.com/downloads"
        exit 1
    fi
    log_success "Git $(git --version | awk '{print $3}') ✓"
}

check_pip() {
    log_info "检查 pip..."
    if ! ${PYTHON_CMD} -m pip --version &> /dev/null; then
        log_warn "pip 未检测到，尝试安装..."
        ${PYTHON_CMD} -m ensurepip --default-pip 2>/dev/null || {
            log_error "pip 安装失败，请手动安装"
            exit 1
        }
    fi
    log_success "pip $(${PYTHON_CMD} -m pip --version | awk '{print $2}') ✓"
}

# =============================================================================
# Installation
# =============================================================================

install_dependencies() {
    log_info "安装 Python 依赖..."
    
    # Core dependencies
    CORE_DEPS="anthropic openai google-api-python-client python-dotenv python-dateutil pytz"
    # CLI dependencies
    CLI_DEPS="pyyaml rich click shellingham"
    # Optional dependencies
    OPTIONAL_DEPS="flask aiohttp uvloop httpx"
    
    ${PYTHON_CMD} -m pip install --upgrade pip -q
    ${PYTHON_CMD} -m pip install ${CORE_DEPS} ${CLI_DEPS} ${OPTIONAL_DEPS} -q
    
    log_success "依赖安装完成"
}

clone_repo() {
    log_info "克隆仓库到 ${INSTALL_DIR}..."
    
    if [ -d "${INSTALL_DIR}" ]; then
        log_warn "目录已存在: ${INSTALL_DIR}"
        read -p "是否覆盖? (y/N): " confirm
        if [ "${confirm}" == "y" ] || [ "${confirm}" == "Y" ]; then
            rm -rf "${INSTALL_DIR}"
        else
            log_info "使用现有目录"
            return 0
        fi
    fi
    
    git clone --depth 1 ${REPO_URL} "${INSTALL_DIR}"
    log_success "仓库克隆完成"
}

setup_venv() {
    log_info "创建虚拟环境..."
    
    VENV_DIR="${INSTALL_DIR}/venv"
    
    if [ -d "${VENV_DIR}" ]; then
        log_warn "虚拟环境已存在，跳过创建"
        return 0
    fi
    
    ${PYTHON_CMD} -m venv "${VENV_DIR}"
    
    # Activate venv and install
    if [ -f "${VENV_DIR}/bin/activate" ]; then
        source "${VENV_DIR}/bin/activate"
    elif [ -f "${VENV_DIR}/Scripts/activate" ]; then
        source "${VENV_DIR}/Scripts/activate"
    fi
    
    pip install --upgrade pip -q
    pip install -r "${INSTALL_DIR}/requirements.txt" -q 2>/dev/null || true
    
    log_success "虚拟环境创建完成"
}

create_entry_points() {
    log_info "创建命令入口..."
    
    # Create symlink or batch wrapper
    if command -v python3 &> /dev/null; then
        PY_BIN=$(command -v python3)
    else
        PY_BIN=$(command -v python)
    fi
    
    # Create hermes command wrapper in PATH
    HERMES_WRAPPER="/usr/local/bin/hermes"
    if [ -w "/usr/local/bin" ]; then
        cat > "${HERMES_WRAPPER}" << 'WRAPPER'
#!/bin/bash
HERMES_DIR="${HOME}/.hermes-agent"
if [ -f "${HERMES_DIR}/venv/bin/hermes" ]; then
    exec "${HERMES_DIR}/venv/bin/hermes" "$@"
elif [ -f "${HERMES_DIR}/venv/Scripts/hermes.exe" ]; then
    exec "${HERMES_DIR}/venv/Scripts/hermes.exe" "$@"
else
    exec python3 "${HERMES_DIR}/cli.py" "$@"
fi
WRAPPER
        chmod +x "${HERMES_WRAPPER}"
        log_success "命令入口创建完成: hermes"
    else
        log_warn "无法写入 /usr/local/bin，创建本地别名代替"
        echo 'alias hermes="python3 ${HOME}/.hermes-agent/cli.py"' >> ~/.bashrc
    fi
}

setup_env_file() {
    log_info "配置环境变量..."
    
    ENV_FILE="${INSTALL_DIR}/.env"
    if [ ! -f "${ENV_FILE}" ]; then
        if [ -f "${INSTALL_DIR}/.env.example" ]; then
            cp "${INSTALL_DIR}/.env.example" "${ENV_FILE}"
            log_success "已创建 .env 文件，请编辑配置: ${ENV_FILE}"
        fi
    else
        log_success "使用现有 .env 配置"
    fi
}

# =============================================================================
# Verification
# =============================================================================

verify_installation() {
    log_info "验证安装..."
    separator
    
    cd "${INSTALL_DIR}"
    
    # Test imports
    if ${PYTHON_CMD} -c "import cli; import hermes_state; import model_tools" 2>/dev/null; then
        log_success "核心模块导入正常"
    else
        log_warn "部分模块导入失败，可能需要安装额外依赖"
    fi
    
    # Check CLI
    if [ -f "${INSTALL_DIR}/cli.py" ]; then
        log_success "CLI 文件存在"
    fi
    
    separator
    log_success "安装验证完成!"
    separator
    echo ""
    echo -e "${GREEN}Hermes Agent 安装成功!${NC}"
    echo ""
    echo "启动方式:"
    echo "  cd ${INSTALL_DIR}"
    echo "  python cli.py"
    echo "  或: hermes  (如果创建了命令入口)"
    echo ""
    echo "配置文件: ${INSTALL_DIR}/.env"
    echo ""
    echo "查看帮助: python cli.py --help"
    echo ""
}

# =============================================================================
# Main
# =============================================================================

main() {
    echo ""
    echo "=============================================================================="
    echo "  Hermes Agent ${HERMES_VERSION} 快速安装脚本"
    echo "  Quick Install Script for Hermes Agent"
    echo "=============================================================================="
    echo ""
    
    detect_os
    separator
    
    check_python
    check_git
    check_pip
    separator
    
    install_dependencies
    separator
    
    clone_repo
    separator
    
    setup_venv
    separator
    
    setup_env_file
    create_entry_points
    separator
    
    verify_installation
}

main "$@"
