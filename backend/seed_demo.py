import hashlib
import os
from backend.database import Document, SessionLocal, User, init_db
from backend.ingestion import extract_chunks_with_metadata, store_chunks_in_vector_db

SAMPLE_SYLLABUS = """UNIT 1: THERMODYNAMICS
1.1 Zeroth and First Law of Thermodynamics
1.2 Isothermal and Adiabatic Processes
1.3 Heat Engines and Carnot Cycle

UNIT 2: PHOTOSYNTHESIS
2.1 Light-Dependent Reactions and Photosystems
2.2 Calvin Cycle and Carbon Fixation
2.3 Limiting Factors of Photosynthesis

UNIT 3: DATA STRUCTURES AND ALGORITHMS
3.1 Hash Tables and Collision Resolution
3.2 Binary Search Trees and Traversals
3.3 Graph Traversal: BFS and DFS
"""

SAMPLE_NOTES = """Thermodynamics Fundamentals
The First Law of Thermodynamics states that energy cannot be created or destroyed, expressed as dU = Q - W, where dU is the change in internal energy, Q is heat added to the system, and W is work done by the system. In an isothermal process, temperature remains constant, so the change in internal energy dU is zero and Q equals W. In an adiabatic process, no heat is exchanged with the surroundings (Q = 0), so dU = -W. A Carnot engine is an idealized heat engine operating between a hot reservoir at temperature Th and a cold reservoir at Tc, with maximum theoretical efficiency equal to 1 - (Tc / Th).


Photosynthesis Overview
Photosynthesis occurs in chloroplasts and consists of two main stages: the light-dependent reactions and the Calvin cycle. Light-dependent reactions take place in the thylakoid membranes where chlorophyll absorbs sunlight to split water molecules, releasing oxygen and producing ATP and NADPH. The Calvin cycle occurs in the stroma and uses ATP and NADPH to fix carbon dioxide into glucose via the enzyme RuBisCO. Light intensity, carbon dioxide concentration, and temperature act as primary limiting factors affecting the rate of photosynthesis.


Data Structures and Algorithms Notes
A hash table maps keys to array indices using a hash function, achieving O(1) average time complexity for insertion, deletion, and lookup. Collisions occur when two keys hash to the same index and are resolved using separate chaining or open addressing. A Binary Search Tree (BST) maintains the invariant that left subtree nodes are smaller than the root and right subtree nodes are larger; an in-order traversal of a BST outputs elements in sorted order. Breadth-First Search (BFS) explores graph vertices level by level using a queue and finds shortest paths in unweighted graphs, while Depth-First Search (DFS) uses a stack or recursion to explore deep paths first.
"""

SAMPLE_PAST_PAPER = """Past Examination Paper 2025
1. State the First Law of Thermodynamics and explain what happens to internal energy during an adiabatic process.
2. Calculate the efficiency formula for a Carnot heat engine operating between two temperatures.
3. Compare the thylakoid light-dependent reactions and the stroma Calvin cycle in photosynthesis.
4. Explain the role of RuBisCO in carbon fixation during the Calvin cycle.
5. How does separate chaining resolve collisions in a hash table, and what is the average lookup complexity?
6. Why does an in-order traversal of a Binary Search Tree return sorted values?
7. Differentiate between BFS and DFS graph traversals in terms of data structures used.
"""


def hash_password(password: str) -> str:
    salt = os.getenv("AUTH_SECRET", "gapfinder-salt")
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()


def seed_demo_user():
    init_db()
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "student@demo.com").first()
        if not user:
            user = User(
                name="Demo Student",
                email="student@demo.com",
                password_hash=hash_password("demo123"),
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        return user
    finally:
        db.close()


def seed_sample_materials(db, user_id: int) -> list[dict]:
    samples = [
        ("sample_syllabus.txt", "syllabus", SAMPLE_SYLLABUS),
        ("sample_study_notes.txt", "notes", SAMPLE_NOTES),
        ("sample_past_paper.txt", "past_paper", SAMPLE_PAST_PAPER),
    ]
    created = []
    for filename, doc_type, content in samples:
        exists = (
            db.query(Document)
            .filter(Document.user_id == user_id, Document.filename == filename)
            .first()
        )
        if exists:
            continue

        path = os.path.join("./storage/uploads", f"{user_id}_{filename}")
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

        chunks = extract_chunks_with_metadata(path, filename, doc_type, user_id)
        count = store_chunks_in_vector_db(chunks)

        doc = Document(
            user_id=user_id,
            filename=filename,
            doc_type=doc_type,
            file_path=path,
            chunk_count=count,
        )
        db.add(doc)
        db.flush()
        created.append({"id": doc.id, "filename": filename, "doc_type": doc_type, "chunks": count})

    db.commit()
    return created


if __name__ == "__main__":
    user = seed_demo_user()
    print(f"Seeded demo user: {user.email}")