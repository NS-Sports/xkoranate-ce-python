"""The bundled sport files, as the sport list shows them."""

import collections
from pathlib import Path

from xkoranate.eventeditor.sportmodel import SPORT_DATA, XkorSportModel
from xkoranate.paths import sportsDir
from xkoranate.xml.xmlsportreader import XkorXmlSportReader


def test_every_sport_file_can_be_picked():
    """The list is keyed by name and laid out by discipline, event and
    scorinator: a file sharing either with another silently hid one of them."""
    sports = [XkorXmlSportReader(str(f)).sport() for f in sorted(Path(sportsDir()).rglob("*.xml"))]
    names = collections.Counter(s.name() for s in sports)
    assert [n for n, count in names.items() if count > 1] == []

    model = XkorSportModel()
    for s in sorted(sports, key=lambda s: s.alphabetizedName()):
        model.insertSport(s)
    hidden = [s.name() for s in sports
              if model.findSport(s.name()).data(SPORT_DATA) is None]
    assert hidden == []
