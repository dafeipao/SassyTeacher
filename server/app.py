# 作业批改助手 · 本地服务入口
# 启动：python -m uvicorn app:app --host 0.0.0.0 --port 8000（或直接 run.bat）
import socket
import sys

# Windows 控制台默认 GBK，强制 UTF-8 输出
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

import config
import db
from routers import batches, classes, grade, grading, review, templates

app = FastAPI(title="作业批改助手")

db.init_db()
config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# API 路由（先注册，优先于静态托管）
app.include_router(classes.router)
app.include_router(templates.router)
app.include_router(batches.router)
app.include_router(grading.router)
app.include_router(review.router)
app.include_router(grade.router)


def lan_ips() -> list:
    """列出本机真实网卡的局域网 IPv4（用 ipconfig 解析，过滤 VMware/VirtualBox/vEthernet 等虚拟网卡）"""
    ips = []
    try:
        import subprocess

        out = subprocess.run(["ipconfig"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        out = ""
    block = ""
    for line in out.splitlines():
        low = line.lower()
        if ("adapter" in low) or ("适配器" in line):
            block = line
        elif "ipv4" in low and ":" in line:
            ip = line.split(":")[-1].strip().split("(")[0].strip()
            bad = any(k in block.lower() for k in ("vmware", "virtualbox", "vethernet", "loopback"))
            if (
                ip
                and not ip.startswith("127.")
                and not ip.startswith("169.254.")
                and not bad
                and ip not in ips
            ):
                ips.append(ip)
    return ips


# 注意：API 路由必须定义在 mount("/") 之前，否则会被静态托管吞掉
@app.get("/api/lan-ips")
def get_lan_ips():
    """返回本机局域网 IP 列表，前端首页展示手机访问地址"""
    return {"code": 0, "data": lan_ips()}


# 照片静态访问（前端 canvas 合成批注时读取原图）
app.mount("/uploads", StaticFiles(directory=str(config.UPLOAD_DIR)), name="uploads")
# 前端 H5（手机浏览器访问的就是它）
app.mount("/", StaticFiles(directory=str(config.WEB_DIR), html=True), name="web")


@app.middleware("http")
async def no_cache_for_frontend(request, call_next):
    """前端静态资源禁用缓存：改版后手机/浏览器刷新即可拿到新页面"""
    response = await call_next(request)
    p = request.url.path
    if p == "/" or p.endswith(".html") or p.startswith("/js/") or p.startswith("/css/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


if __name__ == "__main__":
    import uvicorn

    print("=" * 52)
    print("作业批改助手 · 本地服务已启动")
    print(f"  电脑本机访问: http://127.0.0.1:{config.PORT}")
    ips = lan_ips()
    if ips:
        print("  手机访问（连同一 WiFi，逐个尝试）:")
        for ip in ips:
            print(f"    http://{ip}:{config.PORT}")
    print("  手机打不开时：检查同一WiFi、防火墙（Pigai8000 规则已放行）")
    print("=" * 52)
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="info")
