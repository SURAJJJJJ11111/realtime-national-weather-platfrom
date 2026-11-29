# Creates Kafka topics for NWIP on Windows
$KAFKA_CONTAINER = "nwip_kafka"
$topics = @(
    "weather.sensor",
    "weather.api",
    "weather.citizen",
    "weather.social",
    "weather.verified",
    "weather.alert"
)

foreach ($topic in $topics) {
    Write-Host "Creating topic: $topic"
    docker exec $KAFKA_CONTAINER kafka-topics `
        --create `
        --bootstrap-server localhost:9092 `
        --replication-factor 1 `
        --partitions 3 `
        --topic $topic `
        --if-not-exists
}

Write-Host "Done. Current topics:"
docker exec $KAFKA_CONTAINER kafka-topics --list --bootstrap-server localhost:9092
