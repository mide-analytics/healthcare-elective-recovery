// Extra Sessions - helper table
let
    Source = Table.FromList(List.Transform({0..8}, each _ * 5), Splitter.SplitByNothing(), {"Extra Sessions"}),
    Typed = Table.TransformColumnTypes(Source, {{"Extra Sessions", Int64.Type}})
in
    Typed
