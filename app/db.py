from cassandra.cluster import Cluster
from app.config import CASSANDRA_HOST, CASSANDRA_PORT, CASSANDRA_KEYSPACE

cluster = Cluster([CASSANDRA_HOST], port=CASSANDRA_PORT)
session = cluster.connect(CASSANDRA_KEYSPACE)