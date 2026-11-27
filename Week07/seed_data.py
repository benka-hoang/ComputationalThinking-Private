"""Initial multilingual seed posts so Polyglot Forum is ready to explore immediately."""

from db import ForumDatabase

SAMPLE_POSTS = [
    {
        "author_name": "Elena",
        "category": "Language Exchange",
        "title": "How partial word immersion helps you remember vocabulary faster",
        "body": (
            "Reading full foreign articles can feel overwhelming for beginners, "
            "because too many unfamiliar words break your reading flow. "
            "When you translate only twenty or thirty percent of the words in a friendly forum discussion, "
            "your brain uses surrounding context to guess meanings naturally!"
        ),
        "src_lang": "en",
        "detect_confidence": 1.0,
        "comments": [
            {
                "author_name": "Minh",
                "body": "Mình hoàn toàn đồng ý! Khi đọc từng từ mới xen kẽ trong câu quen thuộc, mình nhớ từ vựng lâu hơn rất nhiều.",
                "src_lang": "vi",
                "detect_confidence": 1.0,
            },
            {
                "author_name": "Lucas",
                "body": "Starting at 25% and moving up to 60% every week makes reading feel like a fun game instead of homework.",
                "src_lang": "en",
                "detect_confidence": 1.0,
            },
        ],
    },
    {
        "author_name": "Minh",
        "category": "Travel & Culture",
        "title": "Kinh nghiệm du lịch Đà Lạt mùa thu cho người mới đi lần đầu",
        "body": (
            "Buổi sáng ở Đà Lạt thường có sương mù nhẹ và không khí rất mát mẻ. "
            "Bạn nên dậy sớm để uống cà phê nóng, ngắm rừng thông và thưởng thức bánh mì xíu mại. "
            "Buổi tối ở chợ đêm khá nhộn nhịp với nhiều món ăn đường phố hấp dẫn."
        ),
        "src_lang": "vi",
        "detect_confidence": 1.0,
        "comments": [
            {
                "author_name": "Sakura",
                "body": "Da Lat sounds peaceful and cozy! I would love to visit the pine forests and try Vietnamese coffee there.",
                "src_lang": "en",
                "detect_confidence": 1.0,
            },
        ],
    },
    {
        "author_name": "Mateo",
        "category": "Daily Life",
        "title": "Mi rutina favorita de fin de semana con libros y café",
        "body": (
            "Cada sábado por la mañana camino hasta una pequeña librería cerca del parque. "
            "Compro un café con leche, leo artículos interesantes y escribo palabras nuevas en mi cuaderno. "
            "Es una manera tranquila de practicar idiomas sin prisa."
        ),
        "src_lang": "es",
        "detect_confidence": 1.0,
        "comments": [
            {
                "author_name": "Camille",
                "body": "C'est une habitude merveilleuse ! Lire avec un bon café rend l'apprentissage beaucoup plus agréable.",
                "src_lang": "fr",
                "detect_confidence": 1.0,
            },
        ],
    },
    {
        "author_name": "Alex",
        "category": "Tech & Coding",
        "title": "Building helpful side projects to practice computational thinking",
        "body": (
            "One of the best ways to improve programming skills is building tools you actually use every day. "
            "Start with a clear problem, design a clean API, add caching so repeated requests stay fast, "
            "and test edge cases early before polishing the interface."
        ),
        "src_lang": "en",
        "detect_confidence": 1.0,
        "comments": [
            {
                "author_name": "Hana",
                "body": "Caching translations in SQLite is such a practical idea because it keeps the slider instant and avoids rate limits.",
                "src_lang": "en",
                "detect_confidence": 1.0,
            },
        ],
    },
]


def seed_if_empty(db: ForumDatabase) -> int:
    """Populate initial multilingual posts if database has zero posts."""
    if db.count_posts() > 0:
        return 0

    created = 0
    for item in SAMPLE_POSTS:
        post = db.create_post(
            author_name=item["author_name"],
            category=item["category"],
            title=item["title"],
            body=item["body"],
            src_lang=item["src_lang"],
            detect_confidence=item["detect_confidence"],
        )
        for comment in item["comments"]:
            db.create_comment(
                post_id=post["id"],
                author_name=comment["author_name"],
                body=comment["body"],
                src_lang=comment["src_lang"],
                detect_confidence=comment["detect_confidence"],
            )
        created += 1
    return created
