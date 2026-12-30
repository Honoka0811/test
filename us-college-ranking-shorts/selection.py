"""採用する写真: candidates.json 内の候補番号(assets/sheets/ の一覧画像を見て選んだもの)。"""
SCHOOL_PHOTOS = {
    "uchicago": [2, 9, 3], "northwestern": [3, 0, 7], "jhu": [2, 5, 10], "duke": [0, 7, 6],
    "penn": [13, 5, 3], "caltech": [3, 4, 8], "stanford": [5, 9, 2], "yale": [1, 6, 9],
    "harvard": [4, 9, 3], "princeton": [4, 10, 8], "mit": [4, 5, 13],
    "wellesley": [2, 6, 4], "westpoint": [3, 9, 5], "hmc": [2, 1, 0], "usna": [1, 2, 3],
    "swarthmore": [0, 2, 3], "pomona": [8, 12, 6], "cmc": [0, 1, 4], "bowdoin": [0, 3, 5],
    "amherst": [2, 0, 3], "williams": [2, 5, 3],
}
PEOPLE_SKIP = set()
