# Traffic Analysis Platform

## Historical Road Traffic Analysis Using Apache Cassandra

### 1. Project Overview

Traffic Analysis is a platform designed to collect, store, and analyze historical road traffic data.

The project uses Apache Cassandra as its NoSQL database to store traffic readings and support different access patterns. A Python analysis engine processes the collected data, while a Streamlit dashboard provides visual insights into traffic conditions.

### 2. Objectives

- Simulate traffic data for a network of 30 roads.
- Collect and store historical traffic readings.
- Design a query-oriented Cassandra data model.
- Analyze traffic congestion and road capacity utilization.
- Identify peak traffic hours and compare weekdays with weekends.
- Visualize the results through an interactive dashboard.

### 3. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Apache Cassandra | NoSQL database |
| FastAPI | Data ingestion and retrieval API |
| Pandas | Data analysis and processing |
| Streamlit | Interactive dashboard |
| Uvicorn | FastAPI application server |

### 4. System Architecture

The application follows this workflow:

1. **Traffic Simulator:** Generates synthetic traffic readings.
2. **FastAPI:** Receives traffic data and provides endpoints for retrieving readings.
3. **Apache Cassandra:** Stores road information and historical traffic readings.
4. **Analysis Engine:** Retrieves data through the API and processes it using Pandas.
5. **Streamlit Dashboard:** Displays analytical results and visualizations.

### 5. Cassandra Data Model

The project uses the `traffic` keyspace with a replication factor of 1 for the single-node prototype.

Three tables are used:

#### `roads`

Stores road reference information:
- `road_id`
- `name`
- `road_type`
- `capacity`
- `free_flow`

#### `readings_by_road_day`

Stores traffic readings partitioned by road and day.

Partition key: `(road_id, day)`

Clustering column: `ts`

This table supports retrieving the historical readings of a specific road for a given day.

#### `readings_by_day`

Stores traffic readings partitioned by day.

Partition key: `day`

Clustering columns: `ts`, `road_id`

This table supports retrieving the readings of the entire road network for a given day.

The two readings tables intentionally duplicate data to support different query patterns without requiring joins.

### 6. Traffic Data

The simulator generates data for:

- 30 roads
- 12,000 traffic readings
- 400 readings per road
- 30-minute sampling intervals

Each reading contains:

- Road identifier
- Timestamp
- Vehicle count
- Average speed
- Occupancy
- Congestion level

The dataset also contains an incident flag used by the simulator as ground truth. This flag is not stored in Cassandra.

### 7. Analysis Features

The analysis engine provides:

- Daily traffic summaries
- Congestion analysis by road
- Peak-hour analysis
- Weekday and weekend comparisons
- Heavy traffic share
- Mean occupancy
- Road capacity utilization statistics

### 8. Installation and Execution

#### Prerequisites

- Python 3.10 or a compatible version
- Apache Cassandra
- pip

#### Install Python Dependencies