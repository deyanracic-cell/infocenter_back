from django.db.models import Lookup


class EfficientInLookup(Lookup):

    lookup_name = "ineff"

    def as_sql(self, compiler, connection):
        lhs, lhs_params = self.process_lhs(compiler, connection)
        rhs, rhs_params = self.process_rhs(compiler, connection)
        params = lhs_params + list(rhs_params)
        return "%s IN (SELECT unnest(ARRAY(%s)))" % (lhs, rhs), params
