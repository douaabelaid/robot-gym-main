"""
LOCAL COACHING CLIENT - Wrapper for local coaching engine
No PC server dependencies - everything runs on Jetson!
"""

import time
from typing import List, Dict


class LocalCoachingClient:
    """
    Local wrapper that mimics the old CoachingClient interface
    but uses the local CoachingEngine directly.
    """
    
    def __init__(self, coaching_engine):
        self.coaching_engine = coaching_engine
        self._last_feedback_time = 0
        
    def process_feedback(self, exercise: str, errors: List[str], angles: Dict, rep_count: int):
        """Process feedback using local coaching engine."""
        self.coaching_engine.process(exercise, errors, angles, rep_count)
        
    def announce_rep(self, rep_count: int, exercise: str):
        """Announce rep milestone."""
        self.coaching_engine.announce_rep(rep_count, exercise)
        
    def speak_immediate(self, text: str):
        """Speak immediately."""
        self.coaching_engine.speak_immediate(text)
        
    def is_speaking(self) -> bool:
        """Check if TTS is currently speaking."""
        return self.coaching_engine.tts.is_speaking()
        
    def get_stats(self) -> Dict:
        """Get coaching statistics."""
        return self.coaching_engine.get_stats()