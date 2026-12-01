import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Anthropic (Claude)
    ANTHROPIC_API_KEY = os.getenv('ANTHROPIC_API_KEY')
    # Ranking needs the most judgment (importance + grouping articles by event)
    # and runs once per digest, so it gets the stronger model.
    RANKING_MODEL = os.getenv('RANKING_MODEL', 'claude-sonnet-5-5')
    SUMMARY_MODEL = os.getenv('SUMMARY_MODEL', 'claude-haiku-5-5')
    TITLE_MODEL = os.getenv('TITLE_MODEL', 'claude-haiku-5-5')
    # low | medium | high | xhigh | max - how much the model thinks before answering
    RANKING_EFFORT = os.getenv('RANKING_EFFORT', 'medium')
    SUMMARY_EFFORT = os.getenv('SUMMARY_EFFORT', 'low')
    TITLE_EFFORT = os.getenv('TITLE_EFFORT', 'low')
    # Credit you have loaded, in USD. Enables "remaining budget" in the admin message.
    LLM_BUDGET_USD = float(os.environ['LLM_BUDGET_USD']) if os.getenv('LLM_BUDGET_USD') else None
    LLM_USAGE_FILE = os.getenv('LLM_USAGE_FILE', 'llm_usage.json')
    
    # Telegram
    TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
    TELEGRAM_CHANNEL_ID = os.getenv('TELEGRAM_CHANNEL_ID')
    ADMIN_USER_ID = os.getenv('ADMIN_USER_ID')  # Optional: Telegram user ID for admin notifications
    
    # Tagesschau API
    TAGESSCHAU_API_URL = os.getenv('TAGESSCHAU_API_URL', 'https://www.tagesschau.de/api2u/homepage/')
    
    # Schedule
    FETCH_TIMES = os.getenv('FETCH_TIMES', '08:00,21:00').split(',')
    TIMEZONE = os.getenv('TIMEZONE', 'Europe/Berlin')
    
    # Storage
    LAST_FETCH_FILE = os.getenv('LAST_FETCH_FILE', 'last_fetch.json')
    LOG_FILE = os.getenv('LOG_FILE', 'bot.log')
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    
    # News Selection
    NEWS_COUNT = int(os.getenv('NEWS_COUNT', '3'))
    MAX_SUMMARY_SENTENCES = int(os.getenv('MAX_SUMMARY_SENTENCES', '3'))
    # Size of the ranked candidate pool the LLM returns before topic deduplication
    RANKING_CANDIDATE_COUNT = int(os.getenv('RANKING_CANDIDATE_COUNT', '10'))
    # Word overlap above which two articles count as the same story (1.0 disables)
    TOPIC_SIMILARITY_THRESHOLD = float(os.getenv('TOPIC_SIMILARITY_THRESHOLD', '0.5'))

    # Carry-over pool: articles seen in earlier runs but never posted
    ARTICLE_POOL_FILE = os.getenv('ARTICLE_POOL_FILE', 'article_pool.json')
    # Below this many fresh articles, top the pool up with carried-over ones
    MIN_POOL_SIZE = int(os.getenv('MIN_POOL_SIZE', '6'))
    # How long an unposted article stays eligible to be carried over
    CARRYOVER_MAX_AGE_HOURS = int(os.getenv('CARRYOVER_MAX_AGE_HOURS', '24'))
    # How long posted ids are remembered, so they cannot resurface as leftovers
    POSTED_RETENTION_HOURS = int(os.getenv('POSTED_RETENTION_HOURS', '48'))
    # Skip carried-over articles whose topic was already posted recently
    SKIP_CARRYOVER_POSTED_TOPICS = os.getenv('SKIP_CARRYOVER_POSTED_TOPICS', 'true').lower() == 'true'
    
    @classmethod
    def validate(cls):
        """Validate required configuration"""
        required = [
            ('ANTHROPIC_API_KEY', cls.ANTHROPIC_API_KEY),
            ('TELEGRAM_BOT_TOKEN', cls.TELEGRAM_BOT_TOKEN),
            ('TELEGRAM_CHANNEL_ID', cls.TELEGRAM_CHANNEL_ID),
        ]
        
        missing = [name for name, value in required if not value]
        if missing:
            raise ValueError(f"Missing required configuration: {', '.join(missing)}")
