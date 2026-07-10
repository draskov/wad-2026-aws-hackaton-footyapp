from backend.models import Player, Venue


PLAYERS = [
    Player("player-001", "Marko", "ADVANCED", 8.2, ["Thursday Regulars"], 0.92, ["6v6", "7v7"], ["indoor", "outdoor"], "Kreuzberg"),
    Player("player-002", "Stefan", "ADVANCED", 8.0, ["Thursday Regulars"], 0.91, ["6v6"], ["indoor"], "Neukolln"),
    Player("player-003", "Ivan", "INTERMEDIATE", 6.4, ["Thursday Regulars"], 0.88, ["5v5", "6v6"], ["indoor", "outdoor"], "Kreuzberg"),
    Player("player-004", "Petar", "INTERMEDIATE", 6.5, ["Thursday Regulars"], 0.85, ["6v6", "7v7"], ["outdoor"], "Mitte"),
    Player("player-005", "Alex", "INTERMEDIATE", 6.1, ["Thursday Regulars"], 0.82, ["5v5", "6v6"], ["indoor"], "Wedding"),
    Player("player-006", "Nikola", "INTERMEDIATE", 6.2, ["Thursday Regulars"], 0.81, ["6v6"], ["indoor", "outdoor"], "Prenzlauer Berg"),
    Player("player-007", "Jonas", "BEGINNER", 4.8, ["Thursday Regulars"], 0.78, ["5v5"], ["outdoor"], "Kreuzberg"),
    Player("player-008", "David", "BEGINNER", 4.7, ["Thursday Regulars"], 0.76, ["5v5", "6v6"], ["indoor"], "Friedrichshain"),
    Player("player-009", "Emir", "INTERMEDIATE", 6.7, ["Thursday Regulars"], 0.74, ["6v6", "7v7"], ["indoor"], "Kreuzberg"),
    Player("player-010", "Tom", "BEGINNER", 5.0, ["Thursday Regulars"], 0.72, ["5v5"], ["outdoor"], "Moabit"),
    Player("player-011", "Milan", "INTERMEDIATE", 6.6, ["Thursday Regulars", "Reserve Pool"], 0.69, ["6v6"], ["indoor"], "Kreuzberg"),
    Player("player-012", "Luka", "BEGINNER", 4.9, ["Thursday Regulars", "Reserve Pool"], 0.67, ["5v5", "6v6"], ["indoor", "outdoor"], "Mitte"),
    Player("player-013", "Nermin", "INTERMEDIATE", 6.0, ["Reserve Pool"], 0.66, ["5v5"], ["outdoor"], "Neukolln"),
    Player("player-014", "Sasha", "ADVANCED", 7.7, ["Reserve Pool"], 0.65, ["6v6", "7v7"], ["indoor"], "Charlottenburg"),
    Player("player-015", "Chris", "INTERMEDIATE", 5.9, ["Thursday Regulars"], 0.63, ["5v5", "6v6"], ["outdoor"], "Tempelhof"),
    Player("player-016", "Omar", "BEGINNER", 4.5, ["Thursday Regulars"], 0.61, ["5v5"], ["indoor"], "Mitte"),
    Player("player-017", "Rade", "INTERMEDIATE", 6.3, ["Thursday Regulars"], 0.59, ["6v6"], ["indoor"], "Kreuzberg"),
    Player("player-018", "Jan", "BEGINNER", 4.6, ["Thursday Regulars"], 0.58, ["5v5"], ["outdoor"], "Wedding"),
]


VENUES = [
    Venue(
        "venue-001",
        "Berlin Sports Arena",
        "INDOOR",
        ["5v5", "6v6"],
        96,
        12,
        "Kreuzberg",
        0.84,
        [{"date": "Friday", "start": "20:00", "end": "21:30"}],
    ),
    Venue(
        "venue-002",
        "Kreuzberg Outdoor Pitch",
        "OUTDOOR",
        ["5v5", "6v6", "7v7"],
        72,
        14,
        "Kreuzberg",
        0.68,
        [{"date": "Friday", "start": "19:30", "end": "21:00"}],
    ),
    Venue(
        "venue-003",
        "Mitte Futsal Hall",
        "INDOOR",
        ["5v5"],
        110,
        10,
        "Mitte",
        0.93,
        [{"date": "Friday", "start": "18:00", "end": "19:30"}],
    ),
]
