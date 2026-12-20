from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    mongodb_uri: str = "mongodb://localhost:27017"
    database_name: str = "playvision"
    jwt_secret: str = "change-me"
    upload_dir: str = "uploads"
    max_upload_mb: int = 500
    yolo_model_path: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
