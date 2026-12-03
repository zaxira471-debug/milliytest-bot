"""Tests for SQLite schema, idempotent seeding, voting, materials, and study plans."""

from __future__ import annotations

from bot.db.database import Database
from bot.db.models import Repository
from bot.db.seed import SEED_DATA, seed_initial_data


async def test_seed_is_idempotent(db: Database, repo: Repository) -> None:
    subjects_before = await repo.list_subjects()
    assert len(subjects_before) == len(SEED_DATA)

    second = await seed_initial_data(db)
    assert second == {"subjects": 0, "topics": 0, "materials": 0}
    subjects_after = await repo.list_subjects()
    assert len(subjects_after) == len(SEED_DATA)


async def test_vote_updates_status_and_study_plan(repo: Repository) -> None:
    await repo.upsert_user(101, "talaba", "Dilshod")
    subjects = await repo.list_subjects()
    topics = await repo.list_topics_by_subject(subjects[0]["id"])
    topic_id = topics[0]["id"]

    # Vote hard -> automatically adds to study plan
    updated = await repo.cast_vote(101, topic_id, "hard")
    assert updated is not None
    assert updated["hard_count"] == 1
    assert updated["total_votes"] == 1

    plan = await repo.list_user_study_plan(101)
    assert len(plan) == 1
    assert plan[0]["topic_id"] == topic_id
    assert plan[0]["is_done"] == 0

    # Change vote to learned -> updates single vote row & marks study plan done
    updated_learned = await repo.cast_vote(101, topic_id, "learned")
    assert updated_learned is not None
    assert updated_learned["hard_count"] == 0
    assert updated_learned["learned_count"] == 1
    assert updated_learned["total_votes"] == 1

    plan_after = await repo.list_user_study_plan(101)
    assert plan_after[0]["is_done"] == 1


async def test_create_subject_topic_and_material(repo: Repository) -> None:
    subj = await repo.create_subject(name="Biologiya", emoji="🧬", description="Genetika")
    assert subj["slug"] == "biologiya"

    topic = await repo.create_topic(subj["id"], "DNK replikatsiyasi", description="S-bosqich")
    assert topic["subject_id"] == subj["id"]

    mat = await repo.add_material(
        topic_id=topic["id"],
        title="Biologiya 10-sinf PDF",
        material_type="pdf",
        telegram_file_id="BQACAgIAAxkBAAM",
        added_by=999001,
    )
    assert mat["material_type"] == "pdf"
    fetched = await repo.get_material(mat["id"])
    assert fetched is not None
    assert fetched["topic_title"] == "DNK replikatsiyasi"
