"""
Kafka topic constants used across producers and consumers.
"""

TOPIC_SENSOR = "weather.sensor"
TOPIC_API = "weather.api"
TOPIC_CITIZEN = "weather.citizen"
TOPIC_SOCIAL = "weather.social"       # reserved for future social media integration
TOPIC_VERIFIED = "weather.verified"
TOPIC_ALERT = "weather.alert"

ALL_TOPICS = [
    TOPIC_SENSOR,
    TOPIC_API,
    TOPIC_CITIZEN,
    TOPIC_SOCIAL,
    TOPIC_VERIFIED,
    TOPIC_ALERT,
]
