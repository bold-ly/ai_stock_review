#!/usr/bin/env python3
"""
股市复盘系统启动脚本
自动启动后端API服务和前端开发服务器
"""

import os
import sys
import subprocess
import time
import threading
import signal
from pathlib import Path

class SystemStarter:
    def __init__(self):
        self.backend_process = None
        self.frontend_process = None
        self.running = True
        
    def check_dependencies(self):
        """检查系统依赖"""
        print("🔍 检查系统依赖...")
        
        # 检查Python
        try:
            python_version = sys.version_info
            if python_version.major < 3 or (python_version.major == 3 and python_version.minor < 8):
                print("❌ Python版本过低，需要Python 3.8+")
                return False
            print(f"✅ Python {python_version.major}.{python_version.minor}.{python_version.micro}")
        except Exception as e:
            print(f"❌ Python检查失败: {e}")
            return False
            
        # 检查Node.js
        try:
            result = subprocess.run(['node', '--version'], capture_output=True, text=True)
            if result.returncode == 0:
                node_version = result.stdout.strip()
                print(f"✅ Node.js {node_version}")
            else:
                print("❌ Node.js未安装或不在PATH中")
                return False
        except FileNotFoundError:
            print("❌ Node.js未安装")
            return False
            
        # 检查npm
        try:
            result = subprocess.run(['npm', '--version'], capture_output=True, text=True)
            if result.returncode == 0:
                npm_version = result.stdout.strip()
                print(f"✅ npm {npm_version}")
            else:
                print("❌ npm未安装或不在PATH中")
                return False
        except FileNotFoundError:
            print("❌ npm未安装")
            return False
            
        return True
    
    def install_backend_deps(self):
        """安装后端依赖"""
        print("\n📦 安装后端依赖...")
        
        backend_dir = Path("stock_api")
        if not backend_dir.exists():
            print("❌ 后端目录不存在")
            return False
            
        requirements_file = backend_dir / "requirements.txt"
        if not requirements_file.exists():
            print("❌ requirements.txt文件不存在")
            return False
            
        try:
            result = subprocess.run([
                sys.executable, "-m", "pip", "install", "-r", str(requirements_file)
            ], cwd=str(backend_dir))
            
            if result.returncode == 0:
                print("✅ 后端依赖安装成功")
                return True
            else:
                print("❌ 后端依赖安装失败")
                return False
        except Exception as e:
            print(f"❌ 后端依赖安装异常: {e}")
            return False
    
    def install_frontend_deps(self):
        """安装前端依赖"""
        print("\n📦 安装前端依赖...")
        
        frontend_dir = Path("stock-frontend")
        if not frontend_dir.exists():
            print("❌ 前端目录不存在")
            return False
            
        package_json = frontend_dir / "package.json"
        if not package_json.exists():
            print("❌ package.json文件不存在")
            return False
            
        try:
            result = subprocess.run(["npm", "install"], cwd=str(frontend_dir))
            
            if result.returncode == 0:
                print("✅ 前端依赖安装成功")
                return True
            else:
                print("❌ 前端依赖安装失败")
                return False
        except Exception as e:
            print(f"❌ 前端依赖安装异常: {e}")
            return False
    
    def start_backend(self):
        """启动后端服务"""
        print("\n🚀 启动后端API服务...")
        
        backend_dir = Path("stock_api")
        main_file = backend_dir / "main.py"
        
        if not main_file.exists():
            print("❌ 后端主文件不存在")
            return False
            
        try:
            self.backend_process = subprocess.Popen([
                sys.executable, "main.py"
            ], cwd=str(backend_dir))
            
            print("✅ 后端服务启动中... (http://localhost:8000)")
            return True
        except Exception as e:
            print(f"❌ 后端服务启动失败: {e}")
            return False
    
    def start_frontend(self):
        """启动前端服务"""
        print("\n🚀 启动前端开发服务器...")
        
        frontend_dir = Path("stock-frontend")
        
        try:
            self.frontend_process = subprocess.Popen([
                "npm", "run", "dev"
            ], cwd=str(frontend_dir))
            
            print("✅ 前端服务启动中... (http://localhost:8080)")
            return True
        except Exception as e:
            print(f"❌ 前端服务启动失败: {e}")
            return False
    
    def wait_for_services(self):
        """等待服务启动"""
        print("\n⏳ 等待服务启动...")
        time.sleep(3)
        
        # 检查后端服务
        try:
            import requests
            response = requests.get("http://localhost:8000/health", timeout=5)
            if response.status_code == 200:
                print("✅ 后端服务运行正常")
            else:
                print("⚠️ 后端服务可能未完全启动")
        except Exception:
            print("⚠️ 后端服务连接失败，请稍后手动检查")
        
        print("\n🎉 系统启动完成！")
        print("\n📋 访问地址:")
        print("   前端页面: http://localhost:8080")
        print("   API文档: http://localhost:8000/docs")
        print("   API健康检查: http://localhost:8000/health")
        print("\n💡 提示:")
        print("   - 按 Ctrl+C 停止所有服务")
        print("   - 前端页面可能需要几秒钟加载")
        print("   - 如遇问题请查看控制台日志")
    
    def signal_handler(self, signum, frame):
        """信号处理器"""
        print("\n\n🛑 收到停止信号，正在关闭服务...")
        self.running = False
        self.stop_services()
        sys.exit(0)
    
    def stop_services(self):
        """停止所有服务"""
        if self.backend_process:
            print("🔄 停止后端服务...")
            self.backend_process.terminate()
            try:
                self.backend_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.backend_process.kill()
        
        if self.frontend_process:
            print("🔄 停止前端服务...")
            self.frontend_process.terminate()
            try:
                self.frontend_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.frontend_process.kill()
        
        print("✅ 所有服务已停止")
    
    def run(self):
        """运行系统启动流程"""
        print("=" * 60)
        print("🚀 股市复盘系统 - 自动启动脚本")
        print("=" * 60)
        
        # 注册信号处理器
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
        # 检查依赖
        if not self.check_dependencies():
            print("\n❌ 依赖检查失败，请安装必要的依赖后重试")
            return False
        
        # 安装依赖
        if not self.install_backend_deps():
            print("\n❌ 后端依赖安装失败")
            return False
            
        if not self.install_frontend_deps():
            print("\n❌ 前端依赖安装失败")
            return False
        
        # 启动服务
        if not self.start_backend():
            print("\n❌ 后端服务启动失败")
            return False
            
        if not self.start_frontend():
            print("\n❌ 前端服务启动失败")
            self.stop_services()
            return False
        
        # 等待服务启动
        self.wait_for_services()
        
        # 保持运行
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        
        return True

def main():
    """主函数"""
    starter = SystemStarter()
    success = starter.run()
    
    if not success:
        print("\n💡 手动启动方法:")
        print("   1. 后端: cd stock_api && python main.py")
        print("   2. 前端: cd stock-frontend && npm run dev")
        sys.exit(1)

if __name__ == "__main__":
    main()