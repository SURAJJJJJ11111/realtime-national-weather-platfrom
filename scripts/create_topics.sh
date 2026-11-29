#!/bin/bash
# Creates Kafka topics for the NWIP platform
KAFKA_CONTAINER="nwip_kafka"

topics=(
  "weather.sensor"
  "weather.api"
  "weather.citizen"
  "weather.social"
  "weather.verified"
  "weather.alert"
)

for topic in "${topics[@]}"; do
  echo "Creating topic: $topic"
  docker exec $KAFKA_CONTAINER kafka-topics --create \
    --bootstrap-server localhost:9092 \
    --replication-factor 1 \
    --partitions 3 \
    --topic "$topic" \
    --if-not-exists
done

echo "All Kafka topics created."
docker exec $KAFKA_CONTAINER kafka-topics --list --bootstrap-server localhost:9092
