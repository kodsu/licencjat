"""ortoscore – ocena poprawności ortograficznej polskiego tekstu względem wzorca."""
from .analyze import Analysis, analyze
from .config import Config
from .errors import Error, ErrorCategory, ErrorKind
from .scoring import Score, ScoringConfig, evaluate, score_analysis
from .tokenizer import Token, TokenKind, tokenize

__all__ = ["analyze", "evaluate", "score_analysis", "Analysis", "Config", "Error",
           "ErrorCategory", "ErrorKind", "Score", "ScoringConfig", "Token", "TokenKind",
           "tokenize"]
__version__ = "0.1.0"
