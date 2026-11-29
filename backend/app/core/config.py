from pydantic_settings import BaseSettings
from typing import List, Optional
import json


class Settings(BaseSettings):
    # App
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    PROJECT_NAME: str = "National Weather Intelligence Platform"
    PROJECT_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = "postgresql://nwip:nwip_secret@localhost:5432/nwip_db"

    # JWT
    JWT_SECRET_KEY: str = "changeme_32char_secret_key_here!"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Kafka
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"

    # MQTT
    MQTT_BROKER_HOST: str = "localhost"
    MQTT_BROKER_PORT: int = 1883

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # Weather APIs
    OPENWEATHER_API_KEY: Optional[str] = None
    WEATHERAPI_KEY: Optional[str] = None

    # CORS
    ALLOWED_ORIGINS: str = "http://localhost:3000"

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",")]

    # Upload
    MAX_UPLOAD_SIZE_MB: int = 10

    # Alert / Event / Retention policy
    ALERT_EXPIRY_HOURS: int = 6
    REPORT_RETENTION_DAYS: int = 30

    # AI
    CLASSIFICATION_MODEL_PATH: str = "ai-engine/trained_models/classifier_v1.joblib"
    SIMILARITY_THRESHOLD: float = 0.85
    CREDIBILITY_WEIGHTS_RAW: str = '{"text":0.3,"source":0.2,"location":0.25,"physical":0.25}'

    @property
    def credibility_weights(self) -> dict:
        return json.loads(self.CREDIBILITY_WEIGHTS_RAW)

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
