import unittest
from c3capture.scene_groups import selection_snapshot,clear_selection,restore_selection
from tests.test_scene_groups import Node

class Selectable(Node):
    def __init__(self,name,*kids,selected=False):
        super().__init__(name,*kids);self.selected=selected
    def isSelected(self):return self.selected
    def setSelected(self,state):self.selected=state

class SelectionTests(unittest.TestCase):
    def test_restore_even_on_render_failure(self):
        selected=Selectable('scan',selected=True)
        other=Selectable('other')
        root=Selectable('DB',Selectable('group',selected,other,selected=True))
        original=selection_snapshot(root)
        try:
            clear_selection(root)
            self.assertFalse(any(n.isSelected() for n,_ in original))
            raise RuntimeError('render failed')
        except RuntimeError:pass
        finally:restore_selection(original)
        self.assertTrue(selected.isSelected());self.assertTrue(root.kids[0].isSelected())
        self.assertFalse(other.isSelected())

if __name__=='__main__':unittest.main()
