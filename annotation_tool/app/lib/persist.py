"""Read / write per-annotator question YAML files.

Each annotator owns a single file at questions/<annotator>.yaml. Saving a
question rewrites that whole file (small enough that this is fine — 30
questions per file). Reviews are stored in reviews/<reviewer>_reviews_<author>.yaml.
"""

import os
from datetime import datetime
from typing import Any

import yaml


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
QUESTIONS_DIR = os.path.join(REPO_ROOT, 'questions')
REVIEWS_DIR = os.path.join(REPO_ROOT, 'reviews')


# ----------------------------------------------------------------------
#  Annotator roster (4 people).
#  Replace these with real names in the live deployment — the rest of the
#  app pulls from this list, so changes here propagate automatically.
# ----------------------------------------------------------------------

ANNOTATORS: list[str] = ['luka', 'marko', 'ratko', 'filip']


# Reviewer assignment: round-robin so each reviews exactly one other.
# luka → marko, marko → ratko, ratko → filip, filip → luka.
REVIEW_MAP: dict[str, str] = {
    'luka':   'marko',
    'marko':  'ratko',
    'ratko':  'filip',
    'filip':  'luka',
}


def annotator_file(name: str) -> str:
    return os.path.join(QUESTIONS_DIR, f'{name}.yaml')


def review_file(reviewer: str, author: str) -> str:
    return os.path.join(REVIEWS_DIR, f'{reviewer}_reviews_{author}.yaml')


def _ensure_dirs():
    os.makedirs(QUESTIONS_DIR, exist_ok=True)
    os.makedirs(REVIEWS_DIR, exist_ok=True)


def load_questions(annotator: str) -> list[dict[str, Any]]:
    """Return the list of question dicts for an annotator. Empty list if missing."""
    _ensure_dirs()
    path = annotator_file(annotator)
    if not os.path.exists(path):
        return []
    with open(path) as f:
        data = yaml.safe_load(f) or []
    if not isinstance(data, list):
        # tolerate {questions: [...]} shape too
        data = data.get('questions', []) if isinstance(data, dict) else []
    return data


def save_questions(annotator: str, questions: list[dict[str, Any]]) -> None:
    """Write the annotator's questions YAML, overwriting whatever was there."""
    _ensure_dirs()
    path = annotator_file(annotator)
    payload = sorted(questions, key=lambda q: q.get('id', ''))
    with open(path, 'w') as f:
        yaml.safe_dump(payload, f, sort_keys=False, allow_unicode=True,
                       default_flow_style=False)


def upsert_question(annotator: str, question: dict[str, Any]) -> list[dict[str, Any]]:
    """Insert or update a single question by `id`. Returns the updated list."""
    questions = load_questions(annotator)
    qid = question.get('id')
    found = False
    for i, existing in enumerate(questions):
        if existing.get('id') == qid:
            questions[i] = question
            found = True
            break
    if not found:
        questions.append(question)
    save_questions(annotator, questions)
    return questions


def delete_question(annotator: str, qid: str) -> list[dict[str, Any]]:
    questions = [q for q in load_questions(annotator) if q.get('id') != qid]
    save_questions(annotator, questions)
    return questions


def next_question_id(annotator: str) -> str:
    """Generate the next sequential ID for an annotator: luka.001, luka.002, ..."""
    qs = load_questions(annotator)
    nums = [
        int(q['id'].split('.')[-1])
        for q in qs
        if isinstance(q.get('id'), str) and q['id'].startswith(f'{annotator}.')
        and q['id'].split('.')[-1].isdigit()
    ]
    next_n = (max(nums) + 1) if nums else 1
    return f"{annotator}.{next_n:03d}"


# ----------------------------------------------------------------------
#  Reviews
# ----------------------------------------------------------------------

def load_reviews(reviewer: str, author: str) -> list[dict[str, Any]]:
    _ensure_dirs()
    path = review_file(reviewer, author)
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return yaml.safe_load(f) or []


def upsert_review(reviewer: str, author: str, review: dict[str, Any]) -> list[dict[str, Any]]:
    reviews = load_reviews(reviewer, author)
    qid = review.get('question_id')
    found = False
    for i, existing in enumerate(reviews):
        if existing.get('question_id') == qid:
            reviews[i] = review
            found = True
            break
    if not found:
        reviews.append(review)
    _ensure_dirs()
    with open(review_file(reviewer, author), 'w') as f:
        yaml.safe_dump(reviews, f, sort_keys=False, allow_unicode=True,
                       default_flow_style=False)
    return reviews


def question_template(annotator: str) -> dict[str, Any]:
    """Empty question scaffold for the editor."""
    return {
        'id': next_question_id(annotator),
        'text': '',
        'difficulty': 'hard',
        'min_schema_size': 14,
        'expected_sql': [''],
        'ordered': False,
        'notes': '',
        'author': annotator,
        'status': 'draft',
        'created_at': datetime.utcnow().isoformat(timespec='seconds'),
        'updated_at': datetime.utcnow().isoformat(timespec='seconds'),
    }
