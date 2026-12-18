from unittest import TestCase
from unittest.mock import patch
from servidor.painel import locale
from servidor.painel.locale_schema import WordBatch, SpellState


class Spelling(TestCase):
    def test_one_process(self):
        request = WordBatch(language="pt-BR", words=["Tribo","casa","erradoo","casa"])
        state = SpellState(engine=True, installed=["pt-BR"], words=["tribo"])
        with patch.object(locale,"spelling",return_value=state), patch(
            "servidor.painel.spelling.subprocess.check_output",
            return_value="@hunspell\n*\n\n& erradoo 1 1: errado\n\n"
        ) as run:
            result = locale.check_many(request,"teste")
        self.assertEqual(run.call_count,1)
        self.assertEqual(run.call_args.kwargs["input"],"^casa\n^erradoo\n")
        self.assertTrue(result["Tribo"].valid)
        self.assertEqual(result["erradoo"].suggestions,["errado"])

    def test_reject_control(self):
        with self.assertRaises(ValueError):
            WordBatch(language="pt-BR",words=["ola\n*teste"])
