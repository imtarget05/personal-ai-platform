# Interview guide

## One-minute answer

The platform is a composition of many AI applications. The hard problem is
integrating them behind capability, resource, and approval boundaries.
Capability names alone are insufficient; callers need versioned contracts,
budget/resource limits, dry-run behavior, and explicit failure semantics.

## Questions

- How do you stop an outage from spending externally? Enforce budget/capability
  checks before adapter invocation and keep fallback/dry-run in the critical
  path.
- How do you test it? Pin component versions and simulate provider timeout,
  queue failure, and secret/permission denial with local mocks.
- What is not proven? Full 11-component interoperability, live model quality,
  production uptime, and external spend controls.
