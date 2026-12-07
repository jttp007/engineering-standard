"""MongoDB behaviors cited by 14-technology-standards/databases/mongodb.md."""

from __future__ import annotations

import uuid

import pytest
from pymongo import ASCENDING, MongoClient
from pymongo.errors import DuplicateKeyError, OperationFailure, WriteError

from conftest import docker_exec, require

CONTAINER = "es-db-mongo"


@pytest.fixture
def client():
    c = MongoClient(require("ES_MONGO_URI"), serverSelectionTimeoutMS=5000, maxPoolSize=10)
    yield c
    c.close()


@pytest.fixture
def db(client):
    name = f"t_{uuid.uuid4().hex[:12]}"
    yield client[name]
    client.drop_database(name)


def find_user_unsafe(db, username):
    return db.users.find_one({"username": username})


def find_user_safe(db, username: object):
    # Accept only the type the query expects; reject objects such as {"$ne": ""}.
    if not isinstance(username, str) or not 1 <= len(username) <= 64:
        raise ValueError("username must be a non-empty string")
    return db.users.find_one({"username": username})


def test_operator_injection_through_untyped_json_input(db) -> None:
    db.users.insert_many([{"username": "alice", "role": "admin"}, {"username": "bob", "role": "user"}])
    attacker_json = {"$ne": ""}  # e.g. parsed from {"username": {"$ne": ""}} in a request body
    assert find_user_unsafe(db, attacker_json) is not None  # matches an arbitrary user
    with pytest.raises(ValueError):
        find_user_safe(db, attacker_json)
    assert find_user_safe(db, "bob")["role"] == "user"


def test_json_schema_validator_rejects_invalid_documents(db) -> None:
    db.create_collection(
        "invoices",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["tenant_id", "amount_minor", "currency"],
                "properties": {
                    "tenant_id": {"bsonType": "string"},
                    "amount_minor": {"bsonType": "long", "minimum": 0},
                    "currency": {"bsonType": "string", "pattern": "^[A-Z]{3}$"},
                    "lines": {"bsonType": "array", "maxItems": 500},
                },
            }
        },
        validationAction="error",
    )
    from bson.int64 import Int64

    db.invoices.insert_one({"tenant_id": "t1", "amount_minor": Int64(1250), "currency": "EUR"})
    with pytest.raises(WriteError, match="Document failed validation"):
        db.invoices.insert_one({"tenant_id": "t1", "amount_minor": Int64(-1), "currency": "EUR"})
    with pytest.raises(WriteError, match="Document failed validation"):
        db.invoices.insert_one({"tenant_id": "t1", "amount_minor": 12.5, "currency": "EUR"})


def test_unique_index_and_explain_show_index_use(db) -> None:
    db.orders.insert_many([{"tenant_id": f"t{i % 50}", "n": i} for i in range(5000)])
    plan = db.orders.find({"tenant_id": "t7"}).explain()["queryPlanner"]["winningPlan"]
    assert "COLLSCAN" in str(plan)
    db.orders.create_index([("tenant_id", ASCENDING), ("n", ASCENDING)], unique=True)
    plan = db.orders.find({"tenant_id": "t7"}).explain()["queryPlanner"]["winningPlan"]
    assert "IXSCAN" in str(plan)
    with pytest.raises(DuplicateKeyError):
        db.orders.insert_one({"tenant_id": "t7", "n": 7})


def test_multi_document_transaction_rolls_back_on_abort(client, db) -> None:
    db.accounts.insert_many([{"_id": "a", "balance": 100}, {"_id": "b", "balance": 0}])
    with client.start_session() as session:
        with pytest.raises(RuntimeError):
            with session.start_transaction():
                db.accounts.update_one({"_id": "a"}, {"$inc": {"balance": -40}}, session=session)
                db.accounts.update_one({"_id": "b"}, {"$inc": {"balance": 40}}, session=session)
                raise RuntimeError("simulated failure before commit")
    assert {d["_id"]: d["balance"] for d in db.accounts.find()} == {"a": 100, "b": 0}

    def transfer(s) -> None:
        db.accounts.update_one({"_id": "a", "balance": {"$gte": 40}}, {"$inc": {"balance": -40}}, session=s)
        db.accounts.update_one({"_id": "b"}, {"$inc": {"balance": 40}}, session=s)

    with client.start_session() as session:
        session.with_transaction(transfer)  # retries TransientTransactionError / unknown commit result
    assert {d["_id"]: d["balance"] for d in db.accounts.find()} == {"a": 60, "b": 40}


def test_readwrite_role_is_confined_to_its_database_but_can_still_drop_collections(client, db) -> None:
    user, password = f"app_{uuid.uuid4().hex[:8]}", uuid.uuid4().hex
    db.command("createUser", user, pwd=password, roles=[{"role": "readWrite", "db": db.name}])
    client["other_tenant_db"].secrets.insert_one({"value": "fictional"})
    db.notes.insert_one({"body": "x"})
    app = MongoClient(
        "127.0.0.1",
        int(require("ES_MONGO_URI").split("@127.0.0.1:", 1)[1].split("/", 1)[0]),
        username=user,
        password=password,
        authSource=db.name,
        directConnection=True,
    )
    try:
        app[db.name].notes.insert_one({"body": "y"})
        with pytest.raises(OperationFailure, match="not authorized"):
            app["other_tenant_db"].secrets.find_one()
        with pytest.raises(OperationFailure, match="not authorized"):
            app[db.name].command("createUser", "escalate", pwd=uuid.uuid4().hex, roles=["root"])
        # Built-in readWrite also allows dropCollection. Use a custom role with only
        # find/insert/update/remove when the application must not be able to drop data.
        app[db.name].notes.drop()
        assert "notes" not in db.list_collection_names()
    finally:
        app.close()
        db.command("dropUser", user)
        client.drop_database("other_tenant_db")


def test_custom_role_without_drop_privilege(client, db) -> None:
    role, user, password = "app_rw_nodrop", f"app_{uuid.uuid4().hex[:8]}", uuid.uuid4().hex
    db.command(
        "createRole",
        role,
        privileges=[
            {"resource": {"db": db.name, "collection": ""}, "actions": ["find", "insert", "update", "remove"]}
        ],
        roles=[],
    )
    db.command("createUser", user, pwd=password, roles=[role])
    db.notes.insert_one({"body": "x"})
    app = MongoClient(
        "127.0.0.1",
        int(require("ES_MONGO_URI").split("@127.0.0.1:", 1)[1].split("/", 1)[0]),
        username=user,
        password=password,
        authSource=db.name,
        directConnection=True,
    )
    try:
        app[db.name].notes.insert_one({"body": "y"})
        with pytest.raises(OperationFailure, match="not authorized"):
            app[db.name].notes.drop()
    finally:
        app.close()
        db.command("dropUser", user)
        db.command("dropRole", role)


def test_mongodump_archive_restores_into_new_database(client, db) -> None:
    db.ledger.insert_many([{"_id": i, "amount_minor": i * 10} for i in range(1, 1001)])
    db.ledger.create_index("amount_minor", unique=True)
    password = require("ES_MONGO_URI").split("root:", 1)[1].split("@", 1)[0]
    archive = docker_exec(
        CONTAINER,
        "sh",
        "-c",
        f'mongodump --quiet --archive --db {db.name} -u root -p "$MONGO_PW" --authenticationDatabase admin',
        secret_env={"MONGO_PW": password},
    )
    restored = f"{db.name}_r"
    try:
        docker_exec(
            CONTAINER,
            "sh",
            "-c",
            f'mongorestore --quiet --archive --nsFrom "{db.name}.*" --nsTo "{restored}.*" -u root -p "$MONGO_PW" --authenticationDatabase admin',
            stdin=archive,
            secret_env={"MONGO_PW": password},
        )
        r = client[restored]
        assert r.ledger.count_documents({}) == 1000
        assert (
            next(r.ledger.aggregate([{"$group": {"_id": None, "s": {"$sum": "$amount_minor"}}}]))["s"]
            == 5005000
        )
        with pytest.raises(DuplicateKeyError):  # indexes survive the round trip
            r.ledger.insert_one({"_id": 5000, "amount_minor": 10})
    finally:
        client.drop_database(restored)
