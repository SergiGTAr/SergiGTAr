"""Offline checks for the profile's public article list."""

import unittest
from unittest.mock import patch
from xml.sax.saxutils import escape

import refresh_notes as feed


def item(slug, day, title="Field note"):
    return (
        f"<item><title>{escape(title)}</title>"
        f"<link>{feed.ORIGIN}/en/articles/{slug}/</link>"
        f"<pubDate>{day} Dec 2026 09:00:00 GMT</pubDate></item>"
    )


def rss(*items):
    return ("<rss><channel>" + "".join(items) + "</channel></rss>").encode()


class ProfileNotes(unittest.TestCase):
    def test_three_distinct_articles_in_date_order(self):
        data = rss(
            item("old", 2), item("new", 15), item("new", 15), item("third", 12),
            item("second", 14), item("extra/path", 17), item("wrong", 16).replace(
                feed.ORIGIN, "https://example.invalid"
            )
        )
        links = [entry[2].split("/")[-2] for entry in feed.notes(data)]
        self.assertEqual(links, ["new", "second", "third"])

    def test_titles_are_one_line_of_plain_text(self):
        data = rss(item("one", 4, "A [title]\nwith <tags> & *stars*"), item("two", 3), item("three", 2))
        block = feed.render(feed.notes(data))
        self.assertEqual(len(block.splitlines()), feed.COUNT + 2)
        self.assertIn(r"A \[title\] with &lt;tags&gt; &amp; \*stars\*", block)
        self.assertTrue(block.startswith(feed.START))
        self.assertTrue(block.endswith(feed.END))

    def test_only_the_notes_change_and_a_repeat_is_a_no_op(self):
        data = rss(item("one", 4), item("two", 3), item("three", 2))
        with patch.object(feed, "README") as readme, patch.object(feed, "fetch", return_value=data), patch("builtins.print"):
            readme.read_text.return_value = f"Intro\n{feed.START}\nOld\n{feed.END}\nEnd\n"
            self.assertEqual(feed.main(), 0)
            expected = f"Intro\n{feed.render(feed.notes(data))}\nEnd\n"
            readme.write_text.assert_called_once_with(expected, encoding="utf-8", newline="\n")
            readme.reset_mock()
            readme.read_text.return_value = expected
            self.assertEqual(feed.main(), 0)
            readme.write_text.assert_not_called()

    def test_invalid_markers_abort_before_fetch(self):
        for content in ["", feed.END + feed.START, feed.START * 2 + feed.END]:
            with self.subTest(content=content), patch.object(feed, "README") as readme:
                readme.read_text.return_value = content
                with patch.object(feed, "fetch") as fetch, patch("builtins.print"):
                    self.assertEqual(feed.main(), 1)
                fetch.assert_not_called()
                readme.write_text.assert_not_called()

    def test_failed_or_partial_feed_preserves_the_readme(self):
        for result in [b"invalid", rss(item("only", 5)), b"<html/>"]:
            with self.subTest(result=result), patch.object(feed, "README") as readme:
                readme.read_text.return_value = feed.START + "\nPrevious list\n" + feed.END
                with patch.object(feed, "fetch", return_value=result), patch("builtins.print"):
                    self.assertEqual(feed.main(), 1)
                readme.write_text.assert_not_called()


if __name__ == "__main__":
    unittest.main()
