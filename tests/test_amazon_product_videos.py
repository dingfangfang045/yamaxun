from amazon_product_videos import extract_product_videos


def test_extract_product_video_fields_from_ld_json():
    html = """
    <html><head>
    <script type="application/ld+json">
    {
      "@context":"https://schema.org",
      "@type":"Product",
      "asin":"B0D2VYBW9J",
      "video": [{
        "@type":"VideoObject",
        "name":"Unboxing Review",
        "duration": 125,
        "contentUrl":"https://cdn.example.com/video.mp4",
        "uploadDate":"2024-09-01",
        "creator": {
          "@type": "Person",
          "name": "Alice",
          "url": "https://example.com/alice"
        }
      }]
    }
    </script>
    </head></html>
    """
    rows = extract_product_videos(html, "https://www.amazon.com/dp/B0D2VYBW9J")
    assert len(rows) == 1
    row = rows[0]
    assert row.asin == "B0D2VYBW9J"
    assert row.video_title == "Unboxing Review"
    assert row.video_duration == "02:05"
    assert row.video_url == "https://cdn.example.com/video.mp4"
    assert row.creator == "Alice"
    assert row.creator_type == "Person"
    assert row.creator_profile == "https://example.com/alice"
    assert row.upload_time == "2024-09-01"
