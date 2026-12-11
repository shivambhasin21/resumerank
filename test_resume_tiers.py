from app import get_status_from_score, build_improvement_suggestion


def test_status_tiers():
    assert get_status_from_score(85) == 'Excellent Fit'
    assert get_status_from_score(70) == 'Good Fit'
    assert get_status_from_score(55) == 'Borderline'
    assert get_status_from_score(25) == 'Reject'


def test_improvement_suggestion_contains_actionable_advice():
    suggestion = build_improvement_suggestion(
        job_description='Python developer with Flask, SQL, APIs, testing.',
        resume_text='Worked on HTML and CSS projects only.',
        score=35,
        ai_scores={'skill': 20, 'experience': 30, 'cert': 40, 'semantic': 35},
    )

    assert 'skills' in suggestion.lower()
    assert 'experience' in suggestion.lower()
    assert 'improve' in suggestion.lower()
