"""Regression checks for release 1.1; all data are synthetic."""
import json
from pathlib import Path
import tempfile
import unittest

import fitz
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from unittest.mock import patch

from sciencecraft.charts import render_chart
from sciencecraft.common import read_json
from sciencecraft.diagrams import graph_svg
from sciencecraft.render import svg_exports


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        (self.root/'data.csv').write_text('x,y,g,e\nA,1,one,0.2\nB,3,one,0.3\nB,5,two,0.4\nC,7,two,0.5\n',encoding='utf-8')
    def tearDown(self):
        plt.close('all')
        self.tmp.cleanup()
    def test_heatmap_transform_matches_provenance(self):
        render_chart({'data':'data.csv','kind':'heatmap','mapping':{'x':'x','y':['y']},'scale':2,'offset':-1,'dpi':72},self.root/'plot',self.root)
        values=read_json(self.root/'plot.data-map.json')['values']
        self.assertEqual([v['plotted'] for v in values],[1,5,9,13])
    def test_grouped_boxes_use_global_categories(self):
        captured=[]
        original=Axes.boxplot
        def capture(axis,*args,**kwargs):
            captured.append(kwargs['positions'])
            return original(axis,*args,**kwargs)
        with patch.object(Axes,'boxplot',capture):
            render_chart({'data':'data.csv','kind':'box','mapping':{'x':'x','y':'y','group':'g'},'dpi':72},self.root/'box',self.root)
        self.assertGreater(captured[1][0],captured[0][1])
        self.assertLess(captured[1][0]-captured[0][1],.5)
        self.assertGreater(captured[1][1],1.5)
    def test_negative_errors_rejected_even_at_zero_scale(self):
        (self.root/'bad.csv').write_text('x,y,e\n1,2,-1\n',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'nonnegative'):
            render_chart({'data':'bad.csv','mapping':{'x':'x','y':'y','yerr':'e'},'scale':0,'error_meaning':'SD'},self.root/'bad',self.root)
    def test_invalid_log_values_rejected(self):
        (self.root/'bad.csv').write_text('x,y\n1,-2\n',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'strictly positive'):
            render_chart({'data':'bad.csv','mapping':{'x':'x','y':'y'},'yscale':'log'},self.root/'bad',self.root)
    def test_physical_export_size(self):
        source=self.root/'figure.svg'
        graph_svg({'nodes':[{'id':'a','label':'A'},{'id':'b','label':'B'}],'edges':[{'id':'ab','source':'a','target':'b'}]},source)
        svg_exports(source,150,width_mm=85)
        with fitz.open(source.with_suffix('.pdf')) as pdf:
            self.assertAlmostEqual(pdf[0].rect.width*25.4/72,85,places=3)
        report=read_json(source.with_suffix('.export.json'))
        self.assertEqual(report['dpi'],150)
    def test_unknown_port_and_relation_rejected(self):
        spec={'nodes':[{'id':'a','label':'A'},{'id':'b','label':'B'}],'edges':[{'id':'ab','source':'a','target':'b','source_port':'missing'}]}
        with self.assertRaisesRegex(ValueError,'Unknown named'):
            graph_svg(spec,self.root/'bad.svg')
        spec['edges'][0]={'id':'ab','source':'a','target':'b','kind':'typo-inhibiton'}
        with self.assertRaisesRegex(ValueError,'Unknown relation'):
            graph_svg(spec,self.root/'bad.svg')


if __name__=='__main__':unittest.main(verbosity=2)
