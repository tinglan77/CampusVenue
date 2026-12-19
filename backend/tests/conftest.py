import os

# Always redirect database-backed tests away from the development database.
# Settings reads process environment variables before values from backend/.env.
os.environ["DB_NAME"] = "campus_venue_test"
os.environ["JWT_SECRET_KEY"] = (
    "unit-test-only-jwt-secret-key-not-for-production-use"
)

