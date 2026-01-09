"""
import dotenv, pymongo, fastapi, python-bsonjs, neo4j
"""
import os

from dotenv import load_dotenv
from pymongo import MongoClient
from neo4j import GraphDatabase, basic_auth

from contextlib import asynccontextmanager
from fastapi import FastAPI

from bson import json_util
import json

db = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    # INIT
    load_dotenv()
    # Mongo init
    MONGODB_URI = os.environ["MONGODB_URI"]
    client = MongoClient(MONGODB_URI)
    db["sample_mflix"] = client.sample_mflix
    #Neo4j init
    driver = GraphDatabase.driver(
        os.environ.get("NEO4J_URI"),
        auth=basic_auth(os.environ.get("NEO4J_USER"), os.environ.get("NEO4J_PASSWD")))
    db["neo4j"] = driver.session(database="neo4j")
    yield
    # SHUTDOWN
    client.close()
    db["neo4j"].close()
    driver.close()

app = FastAPI(lifespan=lifespan)

@app.get("/")
def read_root():
    """
    list all movies (mongoDB)
    """
    return json.loads(json_util.dumps(list(db["sample_mflix"].movies.find().limit(100))))

@app.get("/search")
def search(text: str):
    """
    list a specific movie - the name of the movie or the name of the actor are given in parameter (mongoDB)
    """
    print("lol")
    return json.loads(json_util.dumps(list(db["sample_mflix"].movies.find({"$text": {"$search": "\""+text+"\""}}))))

@app.post("/update")
def update(title: str, champ:str, value:str):
    """
    update informa3on about a specific movie - the name of the movie is given in parameter (mongoDB)
    """
    db["sample_mflix"].movies.update_one({"title": title}, {"$set": {champ: value}})
    return json.loads(json_util.dumps(db["sample_mflix"].movies.find_one({"title": title})))

@app.get("/common")
def common():
    """
    return the number of movies common between mongoDB database & neo4j database (mongoDB & neo4j)
    """
    mongo_movies = list(db["sample_mflix"].movies.find())
    cypher_query = '''MATCH(movie: Movie) RETURN distinct movie.title;'''
    neo4j_movies = db["neo4j"].execute_read(
        lambda tx: tx.run(cypher_query).data())
    mongo_movies_titles = set([mongo_movie["title"] for mongo_movie in mongo_movies])
    neo4j_movies_titles = set([neo4j_movie["movie.title"] for neo4j_movie in neo4j_movies])
    return len(mongo_movies_titles & neo4j_movies_titles)

@app.get("/reviewer")
def reviewer(title:str):
    """
    list users who rated a movie - the name of the movie is given in parameter (neo4j)
    """
    cypher_query = '''
MATCH(n: Movie {title:$title}) < -[: REVIEWED]-(reviewer:Person)
    RETURN distinct reviewer.name LIMIT 25;
'''
    results = db["neo4j"].execute_read(
        lambda tx: tx.run(cypher_query,title=title).data())
    return [result["reviewer.name"] for result in results]

@app.get("/reviewer_and_movies")
def reviewer_and_movies(name:str):
    """
    return a user with the number of movies he has rated and the list of rated movies - the name of the user is given in parameter (neo4j)
    """
    cypher_query = '''
MATCH(movie: Movie) < -[: REVIEWED]-(reviewer:Person {name:$name})
    RETURN reviewer.name as reviewer, count(movie) as number_of_reviewed_movies, collect(movie) as movies LIMIT 25;
'''
    results = db["neo4j"].execute_read(
        lambda tx: tx.run(cypher_query,name=name).data())
    return results