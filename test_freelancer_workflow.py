"""Offline tests for VERA IA freelancer without external dependencies."""
import ast
import json
from pathlib import Path
import unittest

source = Path(__file__).with_name('app.py').read_text(encoding='utf-8')
tree = ast.parse(source)
constants = {'CHECKS'}
funcs = {'assess', 'compose_brief', 'compose_prompt'}
nodes = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in funcs) or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in constants for t in n.targets))]
ns = {'json': json}
exec(compile(ast.Module(body=nodes, type_ignores=[]), 'app.py', 'exec'), ns)

class FreelancerTests(unittest.TestCase):
    def test_triagem(self):
        self.assertEqual(ns['assess']([True] * 6), (True, []))
        self.assertEqual(len(ns['assess']([False] * 6)[1]), 6)

    def brief(self, ai=True, approved=True, title='Descrição de sabonetes', description='5 descrições originais'):
        return ns['compose_brief']('99Freelas', 'Descrição de produtos', title, description, 'Português', '5 textos', None, 'R$ 50', ai, approved)

    def test_brief(self):
        b = self.brief()
        for expected in ['99Freelas', '5 descrições originais', 'R$ 50', 'Não envie ao cliente', 'Permitido pelo cliente']:
            self.assertIn(expected, b)

    def test_gates(self):
        for options in [{'ai': False}, {'approved': False}, {'title': ''}, {'description': ' '}]:
            with self.assertRaises(ValueError):
                self.brief(**options)

    def test_prompt(self):
        for k in ['Proposta', 'Atendimento', 'Oferta de serviço', 'Revisão de entrega']:
            p = ns['compose_prompt'](k, 'Fiverr', 'Texto de exemplo', 'Inglês')
            self.assertIn('Inglês', p)
            self.assertIn('Fiverr', p)
            self.assertIn('Não realize ações externas', p)
            self.assertIn('Texto de exemplo', p)
        with self.assertRaises(ValueError):
            ns['compose_prompt']('Proposta','Upwork',' ', 'Português')

if __name__ == '__main__':
    unittest.main()
