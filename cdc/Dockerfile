# Kafka Connect + Debezium Postgres connector + Confluent AvroConverter.
#
# Vì sao không dùng image debezium/connect: image đó chỉ bundle Apicurio serde,
# KHÔNG có io.confluent.connect.avro.AvroConverter. Image cp-kafka-connect có
# sẵn AvroConverter + confluent-hub để cài Debezium plugin — đây là combo chuẩn
# khi dùng Confluent Schema Registry.
FROM confluentinc/cp-kafka-connect:7.4.0

RUN confluent-hub install --no-prompt debezium/debezium-connector-postgresql:2.4.2
