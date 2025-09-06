"""
Configuration module for gridsnap backend
"""

from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False
    )

    # Application settings
    app_name: str = "gridsnap"
    app_version: str = "1.0.0"
    debug: bool = False

    # Server configuration
    host: str = "0.0.0.0"
    port: int = 8000

    # File upload settings
    max_upload_size_mb: int = 10
    allowed_extensions: str = "jpg,jpeg,png"
    temp_upload_dir: str = "/tmp/gridsnap/uploads"

    # Processing settings
    processing_timeout_seconds: int = 15
    max_concurrent_jobs: int = 5

    # Redis configuration
    redis_url: str = "redis://localhost:6379/0"

    # CORS settings
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Gridfinity settings
    gridfinity_unit_height_mm: int = 7
    default_bin_wall_thickness_mm: float = 2.0
    default_bin_base_thickness_mm: float = 3.0
    mesh_boolean_engine: str = "manifold"  # boolean engine key for trimesh (package: manifold3d)

    @property
    def allowed_extensions_list(self) -> List[str]:
        """Convert comma-separated extensions to list"""
        return [ext.strip().lower() for ext in self.allowed_extensions.split(",")]

    @property
    def cors_origins_list(self) -> List[str]:
        """Convert comma-separated CORS origins to list"""
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def max_upload_size_bytes(self) -> int:
        """Convert MB to bytes"""
        return self.max_upload_size_mb * 1024 * 1024


settings = Settings()
