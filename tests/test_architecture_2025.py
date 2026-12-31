import unittest
from itertools import permutations

import numpy as np

from geoshift.modis_architecture_2025 import extrema, paired


class NonlinearTest(unittest.TestCase):
    def test_joint_bounds_against_complete_enumeration(self):
        rng = np.random.default_rng(731)
        own = rng.normal(size=5)
        cross = rng.normal(size=(5,5))
        truth = np.array([2, np.nan, 4, -1, np.nan])
        allowed = ~np.eye(5, dtype=bool)
        allowed[0,2] = False
        values = []
        for perm in permutations(range(5)):
            if not allowed[np.arange(5),perm].all():
                continue
            pred = cross[np.arange(5),perm]
            def gap(y):
                return np.nanmean(np.abs(y-own)-np.abs(y-pred))
            values.append([gap(truth), gap(np.where(np.isnan(truth),own,truth)),
                           gap(np.where(np.isnan(truth),pred,truth))])
        v = np.asarray(values)
        expected = [v[:,0].min(), v[:,0].max(), v[:,1].min(), v[:,2].max()]
        np.testing.assert_allclose(extrema(own,cross,truth,allowed), expected)

    def test_draws_are_paired_across_models_and_states_have_equal_weight(self):
        a = np.arange(12).reshape(3,4)
        b = np.ones((5,4))
        states, draws = paired({k:np.stack([x,x+2],axis=1) for k,x in [('a',a),('b',b)]})
        np.testing.assert_allclose(states[:,0].mean(0), (a.mean(0)+1)/2)
        np.testing.assert_allclose(draws[:,1]-draws[:,0], 2)

    def test_no_support(self):
        with self.assertRaises(ValueError):
            extrema(np.ones(2), np.ones((2,2)), np.full(2,np.nan), ~np.eye(2,dtype=bool))
