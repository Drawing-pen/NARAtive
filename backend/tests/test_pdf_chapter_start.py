from app.extraction import pdf_utils as pdf


def split(text):
    return pdf.split_chapters(text)


FILLER = "The wind moved across the frozen valley while the soldiers waited near the gate for orders from the captain."


class TestSubtitleGuard:
    def test_a_lone_drop_cap_letter_is_not_taken_as_the_chapter_subtitle(self):
        titles, paras = split(f"Chapter 12\nT\nhe night was cold and the wind howled over the ridge for hours. {FILLER}\n")
        assert titles == ["Chapter 12"]
        assert paras[0][1].startswith("The night was cold")

    def test_a_body_line_that_starts_in_lowercase_is_not_a_subtitle(self):
        titles, _ = split(f'Chapter 13\nidge!" came a call from below\n{FILLER}\n')
        assert titles == ["Chapter 13"]

    def test_a_line_with_quotes_is_not_a_subtitle(self):
        titles, _ = split(f'Chapter 15\nArdelle?" came the voice\n{FILLER}\n')
        assert titles == ["Chapter 15"]

    def test_a_real_subtitle_is_still_joined_to_the_title(self):
        titles, _ = split(f"Chapter 4\nThe Frozen Gate\nSardelle walked slowly along the corridor, counting every step. {FILLER}\n")
        assert titles == ["Chapter 4 — The Frozen Gate"]


class TestMissingFirstLetter:
    def test_a_fragment_such_as_sar_in_the_first_lines_gives_the_missing_letter_and_is_removed(self):
        text = (
            "Chapter 2\nSardelle looked at Sardelle's hands. Sardelle sighed and Sardelle waited by the door for the guards to leave.\n\n"
            "Chapter 3\nardelle knelt near the bottom of the tram shaft, crouching\nSar\nbehind a cage. A few feet away, two soldiers stood to either side of the tunnel.\n"
        )
        _, paras = split(text)
        second = [t for _, t in paras if t.startswith("Sardelle knelt")]
        assert second and "crouching behind a cage" in second[0] and " Sar " not in second[0]

    def test_the_name_is_recovered_from_the_rest_of_the_book_when_no_fragment_is_left(self):
        text = (
            "Chapter 1\nSardelle looked at Sardelle's hands. Sardelle sighed and Sardelle waited. Sardelle was patient with the guards.\n\n"
            "Chapter 2\nardelle walked across the courtyard toward the gate without looking back at anyone there.\n"
        )
        _, paras = split(text)
        assert any(t.startswith("Sardelle walked across") for _, t in paras)

    def test_an_ambiguous_common_word_uses_the_fragment_to_choose_the_letter(self):
        text = (
            f"Chapter 1\nWhen the day ended, then they slept. Then it rained and When morning came they left. {FILLER}\n\n"
            "Chapter 2\nhen Cas woke up, muted daylight flowed in through a Whe porthole near her cot and she sat up slowly.\n"
        )
        _, paras = split(text)
        found = [t for _, t in paras if t.startswith("When Cas woke up")]
        assert found and "through a porthole" in found[0]

    def test_a_glued_fragment_such_as_sardshe_is_cleaned(self):
        text = (
            "Chapter 1\nSardelle looked at Sardelle's hands. Sardelle sighed and Sardelle waited. Sardelle was patient with the guards.\n\n"
            "Chapter 2\nardelle was being followed. SardShe had not seen her pursuer yet but the street was empty and quiet.\n"
        )
        _, paras = split(text)
        found = [t for _, t in paras if t.startswith("Sardelle was being followed")]
        assert found and "She had not seen" in found[0] and "Sard" not in found[0].replace("Sardelle", "")

    def test_a_leading_apostrophe_in_place_of_a_drop_cap_becomes_the_letter(self):
        titles, paras = split(f"Chapter 13\n'he lights of the capital came into view on the dark horizon, bright and cold. {FILLER}\n")
        assert paras[0][1].startswith("The lights of the capital")

    def test_a_lone_capital_that_cannot_be_attached_is_dropped(self):
        _, paras = split(f"Chapter 5\nT\nRidge tucked the spyglass into his pocket and picked his way across the snow. {FILLER}\n")
        assert paras[0][1].startswith("Ridge tucked the spyglass")

    def test_the_pronoun_i_and_the_article_a_are_never_dropped(self):
        _, paras = split(f"Chapter 5\nI\nwalked home slowly and did not look back at the town. {FILLER}\n")
        assert paras[0][1].startswith("I walked home")

    def test_a_chapter_that_really_starts_with_a_lowercase_common_word_is_left_alone(self):
        _, paras = split(f"Chapter 1\nand so it began, with a whisper in the dark corridor beyond the hall. {FILLER}\n")
        assert paras[0][1].startswith("and so it began")

    def test_only_the_first_paragraph_of_a_chapter_is_repaired(self):
        text = f"Chapter 1\nSardelle waited by the door. Sardelle sighed. Sardelle smiled. {FILLER}\n\nardelle was never mentioned again in this part of the story at all.\n"
        _, paras = split(text)
        assert any(t.startswith("ardelle was never") for _, t in paras)


class TestMultiWordGluing:
    def test_three_glued_words_are_separated(self):
        assert pdf.clean_text("He wentbackintothe forest quickly") == "He went back into the forest quickly"

    def test_a_proper_name_is_not_split(self):
        assert pdf.clean_text("Zirkanderstein arrived") == "Zirkanderstein arrived"


class TestStandaloneHeadings:
    def test_a_body_fragment_ending_with_a_period_is_not_a_heading(self):
        titles, _ = split(f"Chapter 2\n{FILLER}\ncontents.\nSardelle waited by the door while the soldiers argued about the order.\n")
        assert titles == ["Chapter 2"]

    def test_a_real_standalone_heading_still_counts(self):
        titles, _ = split(f"Chapter 2\n{FILLER}\n\nEpilogue\nSardelle waited by the door while the soldiers argued about the order.\n")
        assert titles == ["Chapter 2", "Epilogue"]
