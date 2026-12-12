CREATE KEYSPACE IF NOT EXISTS traffic
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

USE traffic;

CREATE TABLE IF NOT EXISTS roads (
    road_id    text PRIMARY KEY,
    name       text,
    road_type  text,      
    capacity   int,        
    free_flow int
);



CREATE TABLE IF NOT EXISTS readings_by_road_day (
    road_id          text,
    day              date,
    ts               timestamp,
    vehicle_count    int,
    avg_speed        double,
    occupancy        double,
    congestion_level text,
    PRIMARY KEY ((road_id, day), ts)
) WITH CLUSTERING ORDER BY (ts DESC);



CREATE TABLE IF NOT EXISTS readings_by_day (
    day              date,
    ts               timestamp,
    road_id          text,
    vehicle_count    int,
    avg_speed        double,
    occupancy        double,
    congestion_level text,
    PRIMARY KEY ((day), ts, road_id)
);