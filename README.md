## Amazon Product Video 提取

脚本 `amazon_product_videos.py` 用于提取亚马逊商品页 Product Video 模块中的视频信息，包含字段：

- 产品ASIN
- 视频标题
- 视频时长
- 视频链接
- 创建者
- 创建者类型
- 创建者主页
- 上传时间

### 用法

```bash
python amazon_product_videos.py "https://www.amazon.com/dp/B0D2VYBW9J?th=1"
```

JSON 输出：

```bash
python amazon_product_videos.py "https://www.amazon.com/dp/B0D2VYBW9J?th=1" --json
```

如果你已手动保存页面 HTML，可离线解析：

```bash
python amazon_product_videos.py "https://www.amazon.com/dp/B0D2VYBW9J?th=1" --html page.html --json
```
