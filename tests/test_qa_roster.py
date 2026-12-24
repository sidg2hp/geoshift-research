import unittest

from geoshift.qa_roster import select


def sample(sale, parcel, market="Nantes", day="2024-01-01"):
    return {"sale_id":sale,"parcel_id":parcel,"market":market,"sale_day":day,"role":"development"}


class QARosterContract(unittest.TestCase):
    def test_excludes_past_sale_and_parcel_and_deduplicates_new(self):
        old = [sample("old", "parcel-a")]
        choices = [sample("old","b"), sample("different","parcel-a"), sample("new1","p"), sample("new2","p")]
        rows = select(choices,old)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["parcel_id"],"p")
        self.assertEqual(rows,select(list(reversed(choices)),old))

    def test_interleaves_strata_and_caps_each(self):
        choices=[sample(str(i),str(i),"Nantes" if i<9 else "Bordeaux",
                        "2024-01-01" if i<14 else "2024-10-01") for i in range(16)]
        rows=select(choices,[])
        self.assertEqual(len(rows),10)
        self.assertEqual([r["market"] for r in rows[:3]],["Bordeaux","Nantes","Bordeaux"])

    def test_fails_closed_on_unknown_identity_or_role(self):
        with self.assertRaises(ValueError):
            select([sample("new","")],[])
        with self.assertRaises(ValueError):
            select([dict(sample("new","b"),role="final")],[])
