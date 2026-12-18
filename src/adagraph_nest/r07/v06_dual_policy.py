"""Optional bridge from the sequential coordinator to the S15 policy."""

from .v06_adaptive import Action, Context, Policy, geometry_features


class AdaptivePolicy:
    def __init__(self, args, problem):
        model = None
        if args.policy_model is not None:
            from .v06_adapt_fit import load_model

            model = load_model(args.policy_model)
        self.policy = Policy(args.policy, args.seed, model=model, exploration_rate=args.exploration_rate)
        self.geometry = geometry_features(problem)
        self.d6_variant = args.d6_variant
        self.packing_variant = "v06-auto" if args.packing_backend == "v06" else "v05-fixed"

    def choose(self, engines, target, allocation, has_source, n, upper, remaining, memory):
        options = tuple(
            Action(
                engine, target, allocation,
                source_mode="own" if engine == "D6" and has_source else "cold",
                variant=self.d6_variant if engine == "D6" else self.packing_variant,
            )
            for engine in engines
        )
        return self.policy.choose(options, Context(n, upper, remaining, self.geometry, memory))
