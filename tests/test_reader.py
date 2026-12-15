import unittest
from reader import TOP, ROW, BOTTOM, FINGER, SAMPLE, paginate, aperture, next_page

class ReaderTest(unittest.TestCase):
    def test_pages_cover_text_exactly(self):
        for w,h in [(320,560),(390,800),(722,360)]:
            pages = paginate(SAMPLE,w,h)
            self.assertEqual(" ".join(" ".join(line for page in pages for line in page).split()), " ".join(SAMPLE.split()))
            self.assertGreaterEqual(len(pages), 2)
            self.assertTrue(all(TOP+ROW*len(page)+BOTTOM<=h for page in pages))
    def test_next_page_blocked_at_ends(self):
        self.assertEqual(next_page(0,3,100,400),0)
        self.assertEqual(next_page(2,3,245,400),2)
        self.assertEqual(next_page(1,3,100,400),0)
        self.assertEqual(next_page(1,3,245,400),2)
    def test_mask_aligns_and_gets_to_last_line(self):
        self.assertEqual(aperture(1,8,True),(TOP,TOP+ROW))
        self.assertEqual(aperture(TOP+2*ROW+FINGER-1,8,True),(TOP,TOP+ROW))
        self.assertEqual(aperture(TOP+2*ROW+FINGER,8,True),(TOP+ROW,TOP+2*ROW))
        self.assertEqual(aperture(999,8,True),(TOP+7*ROW,TOP+8*ROW))
    def test_free_moves_continuously(self):
        for i in range(ROW):
            self.assertEqual(aperture(TOP+FINGER+ROW+i,8,False),(TOP+i,TOP+ROW+i))
    def test_no_content(self):
        self.assertEqual(aperture(60,0,True),(TOP,TOP))

if __name__ == "__main__":
    unittest.main()
