import re
from collections import Counter
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def chapters(revisions, threshold=.25):
    if not revisions:
        return []
    documents = [' '.join([r['subject'], *r['paths']]).lower() for r in revisions]
    try:
        vectors = TfidfVectorizer(token_pattern=r'(?u)\b[a-zA-Z][a-zA-Z0-9]+\b').fit_transform(documents)
        similarities = [float(cosine_similarity(vectors[i-1], vectors[i])[0,0]) for i in range(1,len(revisions))]
    except ValueError:
        similarities = [1.0 if documents[i-1] == documents[i] else 0.0 for i in range(1,len(documents))]
    groups = [[revisions[0]]]
    for r, similarity in zip(revisions[1:], similarities):
        if similarity < threshold or len(groups[-1]) >= 8:
            groups.append([])
        groups[-1].append(r)
    result = []
    for i, group in enumerate(groups, 1):
        paths = Counter(p for r in group for p in r['paths'])
        terms = Counter(re.findall(r'\b[a-zA-Z]{3,}\b', ' '.join(r['subject'] for r in group).lower()))
        label = ', '.join(p for p, _ in paths.most_common(2)) or ' '.join(t for t, _ in terms.most_common(3)) or 'Changes'
        result.append({'name': f'{i}. {label}', 'commits': [r['sha'] for r in group]})
    return result
