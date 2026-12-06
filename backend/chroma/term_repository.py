from hashlib import new

from backend.chroma.connection import get_collection


def upsert_documents(ids, documents, metadata):
    if ids:
        get_collection().upsert(ids=ids, documents=documents, metadatas=metadata)


def upsert_vectors(ids, vectors, metadata):
    if ids:
        get_collection().upsert(ids=ids, embeddings=vectors, metadatas=metadata)


def query_vectors(query_vector, top_k=5):
    collection = get_collection()
    count = collection.count()
    if count == 0 or top_k <= 0:
        return []
    result = collection.query(
        query_embeddings=[query_vector], n_results=min(top_k, count))
    return result["ids"][0]


def delete_vector(vector_id):
    get_collection().delete(ids=[vector_id])


def query_natural_language(query_text: str, top_k: int):
    if (query_text is None or query_text.strip() == "" or top_k <= 0):
        raise ValueError("Invalid query_text or top_k")

    collection = get_collection()
    if (collection.count() == 0):
        raise LookupError("No vectors in the collection to query against.")

    result = collection.query(query_texts=[query_text], n_results=top_k)
    return result["ids"][0]


def delete_vectors_by_file(file_of_origin: str):
    if (file_of_origin is None or file_of_origin.strip() == ""):
        raise ValueError("Invalid file_of_origin")

    collection = get_collection()
    if (collection.count() == 0):
        raise LookupError("No vectors in the collection to delete.")

    # Query for all vectors with the specified file_of_origin
    result = collection.query(
        query_texts=[f"file_of_origin:{file_of_origin}"], n_results=collection.count()
    )
    vector_ids_to_delete = result["ids"][0]

    if not vector_ids_to_delete:
        raise LookupError(
            f"No vectors found for file_of_origin: {file_of_origin}")

    # Delete the vectors by their IDs
    collection.delete(ids=vector_ids_to_delete)
