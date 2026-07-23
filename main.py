import math
import random
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import streamlit as st


# ============================================================
# Domain model
# ============================================================

DICE_GLYPHS = {1: "⚀", 2: "⚁", 3: "⚂", 4: "⚃", 5: "⚄", 6: "⚅"}
WESTERN_NAMES = ["Javier", "Irish", "West Dickens"]


# More than 500 unique, family-friendly Western banter combinations are generated
# locally from these phrase parts. No database or external service is required.
BANTER_OPENERS = {
    "Javier": [
        "Easy now, amigo", "Listen closely, friend", "The desert is watching",
        "Keep that hand steady", "I have seen braver bets", "Do not blink now",
        "The cards are not here to save you", "Your cup sounds nervous",
        "This table remembers liars", "The sun is setting on that wager",
        "A quiet man hears every shaky die", "Let us settle this cleanly",
    ],
    "Irish": [
        "By all the dusty bottles", "Steady there, partner", "That is a lively claim",
        "I nearly spilled my drink", "Hear that old table creak", "Well now, fortune smiles",
        "I have heard taller tales", "Keep your hat tied down", "The saloon has gone quiet",
        "There is thunder in that cup", "My luck has not left yet", "Pull up your courage",
    ],
    "West Dickens": [
        "My discerning customer", "Observe a master at work", "By scientific calculation",
        "A remarkable demonstration", "Consider the evidence", "Fortune favors good presentation",
        "My patented instinct says", "For educational purposes", "The odds have spoken",
        "A premium wager indeed", "No refunds on bad guesses", "Behold professional confidence",
    ],
}

BANTER_CORES = {
    "raise": [
        "your last bid had less backbone than a tumbleweed",
        "I am raising the price of your doubt",
        "let us see whether your nerve matches your voice",
        "this bid rides farther than yours",
        "the next step is steeper than it looks",
        "I reckon your confidence just got expensive",
        "you may want to count your remaining dice",
        "the table has room for one more bold claim",
        "I brought a stronger number to this argument",
        "your safe little wager ends here",
        "I can hear hesitation under that cup",
        "this ought to make the room a little warmer",
    ],
    "bluff": [
        "that story has too many holes in its saddle",
        "I call that claim dust and smoke",
        "your numbers do not ride together",
        "let us lift the cups and end the mystery",
        "I would not buy that tale for one cent",
        "the truth is about to walk through the door",
        "your wager sounds lonelier than it should",
        "I have heard enough wind for one turn",
        "that bid is wearing borrowed boots",
        "time to see what is hiding under the leather",
        "your confidence just outran the arithmetic",
        "I am putting that tall tale on trial",
    ],
    "spot": [
        "I say the count lands exactly on the mark",
        "not one more and not one less",
        "the number is sitting right where I expected",
        "fortune has drawn a perfect circle",
        "this count fits tighter than a new holster",
        "I will stake a die on the exact number",
        "the table has already whispered the answer",
        "there is no room left on either side of that bid",
        "I reckon the count is sharp as a pin",
        "the truth is balanced on that exact figure",
        "I am calling the center of the target",
        "this wager stops precisely here",
    ],
    "win": [
        "that lost die may teach a useful lesson",
        "the table collected its fee from you",
        "fortune tipped its hat in my direction",
        "that round belongs on my side of the ledger",
        "your cup feels a little lighter now",
        "the truth arrived before your rescue",
        "one die fewer makes the next claim interesting",
        "the dust has settled in my favor",
        "the table rewarded a steadier hand",
        "that wager took the long road home",
        "my arithmetic survived the shootout",
        "the saloon heard the result clearly",
    ],
    "lose": [
        "enjoy that point because the trail is not over",
        "one bad turn does not empty my saddlebag",
        "the next roll will remember this",
        "fortune borrowed a die and owes me interest",
        "you found the mark this time",
        "I will answer that result in the next round",
        "the table got one past me",
        "do not mistake a stumble for surrender",
        "that was a clean hit, but I am still seated",
        "my cup is lighter, not my nerve",
        "the dust caught my eyes for one round",
        "keep smiling while the luck lasts",
    ],
}

BANTER_CLOSERS = [
    "Choose carefully.", "The cups will tell.", "Let the dice decide.",
    "Keep your nerve.", "The table is listening.", "We shall know soon enough.",
    "No need to rush.", "That is my final word.", "Watch the count.",
    "The truth is under those cups.", "Your move, partner.", "Fortune dislikes hesitation.",
]


@dataclass
class Player:
    """Represents one human or AI participant."""

    name: str
    is_human: bool = False
    dice_count: int = 5
    dice: List[int] = field(default_factory=list)

    @property
    def active(self) -> bool:
        """Return True while the player still owns at least one die."""
        return self.dice_count > 0

    def roll(self) -> None:
        """Roll all dice currently owned by this player."""
        self.dice = [random.randint(1, 6) for _ in range(self.dice_count)]

    def lose_die(self) -> None:
        """Remove one die, never allowing a negative count."""
        self.dice_count = max(0, self.dice_count - 1)
        if not self.active:
            self.dice = []

    def known_matches(self, face: int) -> int:
        """Count dice that exactly match the requested face."""
        return sum(1 for die in self.dice if die == face)


@dataclass(frozen=True)
class Bid:
    """An immutable bid of quantity dice showing one face from 1 through 6."""

    quantity: int
    face: int
    bidder_index: int

    def is_higher_than(self, other: Optional["Bid"]) -> bool:
        """Use RDR-style ordering: quantity first, then face."""
        if self.quantity < 1 or self.face not in range(1, 7):
            return False
        if other is None:
            return True
        return (self.quantity, self.face) > (other.quantity, other.face)

    def label(self) -> str:
        """Return a compact readable form of the bid."""
        return f"{self.quantity} × {DICE_GLYPHS[self.face]} ({self.face})"


class Game:
    """Owns all game state, rules, probability logic, and AI decisions."""

    def __init__(self, ai_count: int, difficulty: str) -> None:
        self.difficulty = difficulty
        self.players: List[Player] = [Player("You", is_human=True)]
        self.players.extend(Player(name) for name in WESTERN_NAMES[:ai_count])
        self.current_player_index = 0
        self.current_bid: Optional[Bid] = None
        self.round_number = 0
        self.logs: List[str] = []
        self.winner: Optional[str] = None
        self.recent_taunts: List[str] = []
        self.start_round(0)

    @property
    def total_dice(self) -> int:
        """Return the number of dice currently in play."""
        return sum(player.dice_count for player in self.players if player.active)

    @property
    def current_player(self) -> Player:
        """Return the player whose action is due."""
        return self.players[self.current_player_index]

    def add_log(self, message: str) -> None:
        """Prepend the round number and retain a bounded history."""
        self.logs.append(f"Round {self.round_number}: {message}")
        self.logs = self.logs[-500:]

    def add_bot_banter(self, bot_index: int, event: str) -> None:
        """Add varied, non-abusive Western banter for an AI action or result."""
        bot = self.players[bot_index]
        if bot.is_human or bot.name not in BANTER_OPENERS:
            return
        cores = BANTER_CORES.get(event, BANTER_CORES["raise"])
        candidates = [
            f"{opener}, {core}. {closer}"
            for opener in BANTER_OPENERS[bot.name]
            for core in cores
            for closer in BANTER_CLOSERS
        ]
        available = [line for line in candidates if line not in self.recent_taunts]
        line = random.choice(available or candidates)
        self.recent_taunts.append(line)
        self.recent_taunts = self.recent_taunts[-40:]
        self.add_log(
            f'<span class="bot-banter"><b>{bot.name}:</b> “{line}”</span>'
        )

    def active_indices(self) -> List[int]:
        """Return indices of all non-eliminated players."""
        return [i for i, player in enumerate(self.players) if player.active]

    def next_active_index(self, start_index: int) -> int:
        """Find the next active player clockwise after start_index."""
        for offset in range(1, len(self.players) + 1):
            candidate = (start_index + offset) % len(self.players)
            if self.players[candidate].active:
                return candidate
        return start_index

    def normalize_starter(self, preferred_index: int) -> int:
        """Use the preferred starter if active, otherwise the next survivor."""
        if self.players[preferred_index].active:
            return preferred_index
        return self.next_active_index(preferred_index)

    def start_round(self, starter_index: int) -> None:
        """Roll every active hand and clear the previous bid."""
        self.check_winner()
        if self.winner:
            return
        self.round_number += 1
        self.current_bid = None
        for player in self.players:
            if player.active:
                player.roll()
        self.current_player_index = self.normalize_starter(starter_index)
        self.add_log(f"Dice were rolled. {self.current_player.name} acts first.")

    def check_winner(self) -> None:
        """Set the winner when exactly one player remains."""
        survivors = [player for player in self.players if player.active]
        if len(survivors) == 1:
            self.winner = survivors[0].name
            self.add_log(f"{self.winner} wins the game!")

    def validate_bid(self, quantity: int, face: int) -> Tuple[bool, str]:
        """Validate bounds and strict lexicographic raise ordering."""
        if quantity < 1:
            return False, "Quantity must be at least 1."
        if quantity > self.total_dice:
            return False, f"Quantity cannot exceed the {self.total_dice} dice in play."
        if face not in range(1, 7):
            return False, "Bid face must be between 1 and 6."
        candidate = Bid(quantity, face, self.current_player_index)
        if not candidate.is_higher_than(self.current_bid):
            return False, "The new bid must have a higher quantity, or the same quantity with a higher face."
        return True, ""

    def raise_bid(self, quantity: int, face: int) -> Tuple[bool, str]:
        """Place a valid bid and pass play clockwise."""
        if self.winner:
            return False, "The game is already over."
        valid, reason = self.validate_bid(quantity, face)
        if not valid:
            return False, reason
        actor = self.current_player
        self.current_bid = Bid(quantity, face, self.current_player_index)
        self.add_log(f"{actor.name} raises to {self.current_bid.label()}.")
        self.current_player_index = self.next_active_index(self.current_player_index)
        return True, "Bid accepted."

    def actual_bid_count(self, bid: Optional[Bid] = None) -> int:
        """Count exact target faces across all active hands."""
        target = bid or self.current_bid
        if target is None:
            return 0
        return sum(
            1
            for player in self.players
            if player.active
            for die in player.dice
            if die == target.face
        )

    def reveal_text(self) -> str:
        """Return all revealed hands with large, readable dice for the game log."""
        hands = []
        for player in self.players:
            if player.dice:
                glyphs = " ".join(
                    f'<span class="log-die">{DICE_GLYPHS[die]}</span>'
                    for die in player.dice
                )
                hands.append(
                    f'<span class="log-player-name">{player.name}:</span> {glyphs}'
                )
        return '<span class="log-hand-separator"> | </span>'.join(hands)

    def call_bluff(self) -> Tuple[bool, str]:
        """Resolve a bluff call, remove one die, then begin a new round."""
        if self.current_bid is None:
            return False, "There is no bid to challenge."
        caller_index = self.current_player_index
        bidder_index = self.current_bid.bidder_index
        actual = self.actual_bid_count()
        bid_quantity = self.current_bid.quantity
        self.add_log(f"{self.players[caller_index].name} calls BLUFF. Reveal: {self.reveal_text()}")
        self.add_log(f"Actual matching dice: {actual}; bid quantity: {bid_quantity}.")
        loser_index = bidder_index if actual < bid_quantity else caller_index
        loser = self.players[loser_index]
        loser.lose_die()
        self.add_log(f"{loser.name} loses one die and now has {loser.dice_count}.")
        if loser.is_human and not self.players[bidder_index].is_human:
            self.add_bot_banter(bidder_index, "win")
        elif not loser.is_human:
            self.add_bot_banter(loser_index, "lose")
        if not loser.active:
            self.add_log(f"{loser.name} is eliminated.")
        self.check_winner()
        if not self.winner:
            self.start_round(loser_index)
        return True, "Bluff resolved."

    def call_spot_on(self) -> Tuple[bool, str]:
        """Resolve Spot-On according to exact-match rules."""
        if self.current_bid is None:
            return False, "There is no bid to challenge."
        caller_index = self.current_player_index
        caller = self.players[caller_index]
        actual = self.actual_bid_count()
        bid_quantity = self.current_bid.quantity
        self.add_log(f"{caller.name} calls SPOT-ON. Reveal: {self.reveal_text()}")
        self.add_log(f"Actual matching dice: {actual}; bid quantity: {bid_quantity}.")
        if actual == bid_quantity:
            affected = [i for i in self.active_indices() if i != caller_index]
            for index in affected:
                self.players[index].lose_die()
            self.add_log(f"Exact! Every player except {caller.name} loses one die.")
            if not caller.is_human:
                self.add_bot_banter(caller_index, "win")
            starter_index = caller_index
        else:
            caller.lose_die()
            self.add_log(f"Not exact. {caller.name} loses one die and now has {caller.dice_count}.")
            if not caller.is_human:
                self.add_bot_banter(caller_index, "lose")
            starter_index = caller_index
        for player in self.players:
            if player.dice_count == 0 and player.dice:
                player.dice = []
            if not player.active:
                # Avoid duplicate elimination messages by checking recent context is unnecessary;
                # this compact reveal is harmless and keeps state authoritative.
                pass
        eliminated_names = [p.name for p in self.players if not p.active]
        if eliminated_names:
            self.add_log("Eliminated: " + ", ".join(eliminated_names) + ".")
        self.check_winner()
        if not self.winner:
            self.start_round(starter_index)
        return True, "Spot-On resolved."

    @staticmethod
    def binomial_tail(n: int, needed: int, probability: float = 1 / 6) -> float:
        """Calculate P(X >= needed) for X ~ Binomial(n, probability)."""
        if needed <= 0:
            return 1.0
        if needed > n:
            return 0.0
        return sum(
            math.comb(n, k) * (probability**k) * ((1 - probability) ** (n - k))
            for k in range(needed, n + 1)
        )

    def estimate_bid_probability(self, bid: Bid, observer_index: Optional[int] = None) -> float:
        """
        Estimate bid success with a binomial model.

        For a player observer, their hand is known exactly and every unknown die
        matches the target face with probability 1/6.
        Without an observer, all dice are treated as unknown.
        """
        if observer_index is None:
            known_matches = 0
            unknown_dice = self.total_dice
        else:
            observer = self.players[observer_index]
            known_matches = observer.known_matches(bid.face)
            unknown_dice = self.total_dice - observer.dice_count
        needed = bid.quantity - known_matches
        return self.binomial_tail(unknown_dice, needed, 1 / 6)

    def possible_raises(self) -> List[Tuple[int, int]]:
        """Enumerate every legal raise remaining in this round."""
        candidates: List[Tuple[int, int]] = []
        for quantity in range(1, self.total_dice + 1):
            for face in range(1, 7):
                candidate = Bid(quantity, face, self.current_player_index)
                if candidate.is_higher_than(self.current_bid):
                    candidates.append((quantity, face))
        return candidates

    def choose_intelligent_raise(self, difficulty: str) -> Optional[Tuple[int, int]]:
        """Score legal raises using the AI hand, likelihood, and bluff appetite."""
        options = self.possible_raises()
        if not options:
            return None
        actor_index = self.current_player_index
        scored: List[Tuple[float, Tuple[int, int]]] = []
        for quantity, face in options:
            bid = Bid(quantity, face, actor_index)
            probability = self.estimate_bid_probability(bid, actor_index)
            jump = quantity - (self.current_bid.quantity if self.current_bid else 0)
            own_matches = self.current_player.known_matches(face)
            score = probability + 0.055 * own_matches - 0.025 * max(0, jump - 1)
            scored.append((score, (quantity, face)))
        scored.sort(reverse=True)
        if difficulty == "Medium":
            pool = scored[: min(5, len(scored))]
            return random.choice(pool)[1]
        # Hard occasionally makes a controlled bluff rather than being perfectly readable.
        if random.random() < 0.16:
            plausible = [item for item in scored if 0.18 <= item[0] <= 0.58]
            if plausible:
                return random.choice(plausible)[1]
        return scored[0][1]

    def ai_action(self) -> None:
        """Select and execute exactly one action for the current AI."""
        if self.winner or self.current_player.is_human:
            return
        difficulty = self.difficulty
        actor_index = self.current_player_index
        if self.current_bid is None:
            if difficulty == "Easy":
                quantity, face = random.choice(self.possible_raises())
            else:
                quantity, face = self.choose_intelligent_raise(difficulty) or random.choice(self.possible_raises())
            self.add_bot_banter(actor_index, "raise")
            self.raise_bid(quantity, face)
            return

        probability = self.estimate_bid_probability(self.current_bid, self.current_player_index)
        spot_probability = self.estimate_exact_probability(self.current_bid, self.current_player_index)
        options = self.possible_raises()

        if difficulty == "Easy":
            roll = random.random()
            if roll < 0.16:
                self.add_bot_banter(actor_index, "spot")
                self.call_spot_on()
            elif roll < 0.36 or not options:
                self.add_bot_banter(actor_index, "bluff")
                self.call_bluff()
            else:
                quantity, face = random.choice(options)
                self.add_bot_banter(actor_index, "raise")
                self.raise_bid(quantity, face)
            return

        bluff_threshold = 0.24 if difficulty == "Medium" else 0.16
        spot_threshold = 0.24 if difficulty == "Medium" else 0.30
        if spot_probability >= spot_threshold and random.random() < (0.38 if difficulty == "Medium" else 0.62):
            self.add_bot_banter(actor_index, "spot")
            self.call_spot_on()
        elif probability < bluff_threshold or not options:
            self.add_bot_banter(actor_index, "bluff")
            self.call_bluff()
        else:
            choice = self.choose_intelligent_raise(difficulty)
            if choice is None:
                self.add_bot_banter(actor_index, "bluff")
                self.call_bluff()
            else:
                self.add_bot_banter(actor_index, "raise")
                self.raise_bid(*choice)

    def estimate_exact_probability(self, bid: Bid, observer_index: int) -> float:
        """Calculate exact-match probability conditioned on an observer's hand."""
        observer = self.players[observer_index]
        known = observer.known_matches(bid.face)
        unknown = self.total_dice - observer.dice_count
        needed = bid.quantity - known
        if needed < 0 or needed > unknown:
            return 0.0
        p = 1 / 6
        return math.comb(unknown, needed) * (p**needed) * ((1 - p) ** (unknown - needed))


# ============================================================
# Streamlit presentation and session control
# ============================================================

st.set_page_config(page_title="Frontier Liar's Dice", page_icon="🎲", layout="wide")

st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(circle at top, #3a281d 0%, #1b120d 52%, #0e0907 100%);
        color: #f3dfae;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #26170f 0%, #120b08 100%);
        border-right: 2px solid #8e6a2f;
    }
    h1, h2, h3 { color: #d8ad57 !important; font-family: Georgia, serif; letter-spacing: .04em; }
    .western-title {
        text-align: center; font-family: Georgia, serif; color: #e8c36a;
        text-shadow: 2px 2px #3a160c; font-size: 3rem; font-weight: 900;
        border-top: 3px double #9d772f; border-bottom: 3px double #9d772f;
        padding: .35rem; margin-bottom: 1rem;
    }
    .leather-card {
        background: linear-gradient(145deg, #4a2e1c, #2b190f);
        border: 1px solid #a47a36; border-radius: 10px; padding: 1rem;
        box-shadow: inset 0 0 18px rgba(0,0,0,.45), 0 5px 15px rgba(0,0,0,.3);
        margin-bottom: .75rem;
    }
    .bid-card {
        text-align: center; background: #25150e; border: 2px solid #d1a94e;
        border-radius: 12px; padding: 1.1rem; font-size: 1.15rem;
    }
    .dice-row { font-size: 3rem; letter-spacing: .14rem; color: #f4dfaa; text-align: center; }
    .turn-badge {
        display: inline-block; background: #a52818; color: #fff0c4; padding: .35rem .8rem;
        border-radius: 5px; font-weight: 800; border: 1px solid #dfb45b;
    }
    .log-panel {
        height: 320px; overflow-y: auto; background: #130c08; border: 1px solid #765629;
        border-radius: 8px; padding: .9rem; color: #e5d1a0; font-family: ui-monospace, monospace;
        line-height: 1.85;
    }
    .log-die {
        display: inline-block;
        color: #f7d77c;
        font-family: "Segoe UI Symbol", "Noto Sans Symbols 2", sans-serif;
        font-size: 2rem;
        line-height: 1;
        margin: 0 .08rem;
        vertical-align: middle;
        text-shadow: 0 1px 3px rgba(0, 0, 0, .9);
    }
    .log-player-name {
        color: #e8bd62;
        font-weight: 800;
        white-space: nowrap;
    }
    .bot-banter {
        display: inline-block;
        background: linear-gradient(135deg, #3b2416, #24140d);
        border-left: 4px solid #cf9f43;
        border-radius: 4px 10px 10px 4px;
        color: #f2d9a0;
        font-family: Georgia, serif;
        font-style: italic;
        line-height: 1.45;
        margin: .25rem 0;
        padding: .45rem .7rem;
    }
    .bot-banter b {
        color: #f0bd55;
        font-style: normal;
    }
    .log-hand-separator {
        color: #8e6a2f;
        font-weight: 800;
        margin: 0 .25rem;
    }
    .player-active { color: #efc86f; font-weight: 800; }
    .player-out { color: #8b8177; text-decoration: line-through; }
    div.stButton > button {
        border: 1px solid #d1a94e; background: #6e2519; color: #fff0c4; font-weight: 800;
    }
    div.stButton > button:hover { border-color: #ffe39a; background: #8c3020; color: white; }
    [data-testid="stMetricValue"] { color: #f0c765; }
    </style>
    """,
    unsafe_allow_html=True,
)


def initialize_game(ai_count: int, difficulty: str) -> None:
    """Create a fresh game and mirror requested top-level session keys."""
    st.session_state.game = Game(ai_count, difficulty)
    st.session_state.logs = st.session_state.game.logs
    st.session_state.difficulty = difficulty
    st.session_state.winner = None
    st.session_state.notice = ""


def sync_session() -> None:
    """Keep required convenience keys synchronized with the Game object."""
    game: Game = st.session_state.game
    st.session_state.logs = game.logs
    st.session_state.difficulty = game.difficulty
    st.session_state.winner = game.winner


def run_ai_until_human() -> None:
    """Resolve consecutive AI turns, with a safety cap against accidental loops."""
    game: Game = st.session_state.game
    actions = 0
    while not game.winner and not game.current_player.is_human and actions < 100:
        game.ai_action()
        actions += 1
    sync_session()


if "game" not in st.session_state:
    initialize_game(ai_count=1, difficulty="Medium")

with st.sidebar:
    st.header("Saloon Table")
    selected_difficulty = st.selectbox(
        "Difficulty", ["Easy", "Medium", "Hard"],
        index=["Easy", "Medium", "Hard"].index(st.session_state.game.difficulty),
    )
    selected_ai_count = st.selectbox(
        "Number of AI", [1, 2, 3],
        index=len(st.session_state.game.players) - 2,
    )
    if st.button("New Game", use_container_width=True):
        initialize_game(selected_ai_count, selected_difficulty)
        st.rerun()
    if st.button("Restart Game", use_container_width=True):
        initialize_game(selected_ai_count, selected_difficulty)
        st.rerun()
    with st.expander("Rules"):
        st.markdown(
            """
            - Every player starts with five dice.
            - Every die counts only as the face it actually shows; there are no wildcards.
            - A raise must increase quantity, or keep quantity and increase face.
            - **Call Bluff:** bidder loses a die if the actual count is below the bid; otherwise caller loses one.
            - **Spot-On:** if exact, every other player loses one die; otherwise caller loses one.
            - A player with zero dice is eliminated. Last player standing wins.
            - Any face from 1 through 6 may be bid.
            """
        )

# Apply difficulty immediately without resetting the current match.
st.session_state.game.difficulty = selected_difficulty
sync_session()
run_ai_until_human()
game: Game = st.session_state.game

st.markdown('<div class="western-title">FRONTIER LIAR\'S DICE</div>', unsafe_allow_html=True)

if game.winner:
    st.balloons()
    st.markdown(
        f'<div class="leather-card" style="text-align:center"><h1>🏆 WINNER</h1><h2>{game.winner}</h2></div>',
        unsafe_allow_html=True,
    )
    if st.button("Play Again", use_container_width=True):
        initialize_game(selected_ai_count, selected_difficulty)
        st.rerun()
else:
    # Player status strip
    status_columns = st.columns(len(game.players))
    for column, player in zip(status_columns, game.players):
        with column:
            state_class = "player-active" if player.active else "player-out"
            status = "IN PLAY" if player.active else "ELIMINATED"
            turn = " • TURN" if player.active and player is game.current_player else ""
            st.markdown(
                f'<div class="leather-card"><div class="{state_class}">{player.name}{turn}</div>'
                f'<div>Dice: {player.dice_count}</div><div>{status}</div></div>',
                unsafe_allow_html=True,
            )

    left, right = st.columns([1.15, 1])
    with left:
        st.subheader("Your Dice")
        human = game.players[0]
        dice_view = " ".join(DICE_GLYPHS[die] for die in human.dice) if human.active else "Eliminated"
        st.markdown(f'<div class="leather-card dice-row">{dice_view}</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="turn-badge">Current Turn: {game.current_player.name}</div>',
            unsafe_allow_html=True,
        )

    with right:
        st.subheader("Current Bid")
        if game.current_bid:
            bidder_name = game.players[game.current_bid.bidder_index].name
            human_probability = game.estimate_bid_probability(game.current_bid, 0) * 100
            st.markdown(
                f'<div class="bid-card"><b>{game.current_bid.label()}</b><br>'
                f'Bidder: {bidder_name}<br>Current Bid Success Chance: '
                f'<b>{human_probability:.0f}%</b></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown('<div class="bid-card"><b>No bid yet</b><br>Open the round.</div>', unsafe_allow_html=True)

    st.subheader("Action Panel")
    if game.current_player.is_human and game.players[0].active:
        default_quantity = 1
        default_face = 1
        if game.current_bid:
            default_quantity = min(game.total_dice, game.current_bid.quantity)
            default_face = min(6, game.current_bid.face + 1)
            if (default_quantity, default_face) <= (game.current_bid.quantity, game.current_bid.face):
                default_quantity = min(game.total_dice, game.current_bid.quantity + 1)
                default_face = 1

        action_col, bluff_col, spot_col = st.columns([2, 1, 1])
        with action_col:
            q_col, f_col = st.columns(2)
            with q_col:
                quantity = st.number_input(
                    "Quantity", min_value=1, max_value=max(1, game.total_dice),
                    value=max(1, default_quantity), step=1,
                )
            with f_col:
                face_options = [1, 2, 3, 4, 5, 6]
                face = st.selectbox("Face", face_options, index=face_options.index(default_face))
            if st.button("Raise Bid", use_container_width=True):
                ok, message = game.raise_bid(int(quantity), int(face))
                st.session_state.notice = message
                if ok:
                    run_ai_until_human()
                sync_session()
                st.rerun()
        with bluff_col:
            st.write("")
            st.write("")
            if st.button("Call Bluff", disabled=game.current_bid is None, use_container_width=True):
                _, message = game.call_bluff()
                st.session_state.notice = message
                run_ai_until_human()
                sync_session()
                st.rerun()
        with spot_col:
            st.write("")
            st.write("")
            if st.button("Spot On", disabled=game.current_bid is None, use_container_width=True):
                _, message = game.call_spot_on()
                st.session_state.notice = message
                run_ai_until_human()
                sync_session()
                st.rerun()
    else:
        st.info("AI is considering its move...")
        run_ai_until_human()
        st.rerun()

    notice = st.session_state.get("notice", "")
    if notice:
        if "must" in notice.lower() or "cannot" in notice.lower() or "no bid" in notice.lower():
            st.error(notice)
        else:
            st.success(notice)

st.subheader("Game Log")
log_html = "<br>".join(game.logs[::-1]) if game.logs else "No actions yet."
st.markdown(f'<div class="log-panel">{log_html}</div>', unsafe_allow_html=True)
