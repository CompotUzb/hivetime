import { Menu } from "@base-ui/react/menu"
import { SignOut, UserCircle } from "@phosphor-icons/react"

import { PROFILE } from "@/lib/pages"
import { initials, shownName, type Me } from "@/lib/profile"
import { cn } from "@/lib/utils"

export function Avatar({
  person,
  className,
}: {
  person: { name: string | null; email: string }
  className?: string
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "grid size-8 shrink-0 place-items-center rounded-full border bg-card text-xs font-medium",
        className
      )}
    >
      {initials(person)}
    </span>
  )
}

const ITEM =
  "flex w-full cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-xs outline-none data-highlighted:bg-accent"

// The person's own menu at the top right of every page (Q191).
export function AvatarMenu({ me }: { me: Me }) {
  return (
    <Menu.Root>
      <Menu.Trigger
        aria-label="Your account"
        title={shownName(me)}
        className="cursor-pointer rounded-full outline-none hover:brightness-150 focus-visible:ring-2 focus-visible:ring-ring"
      >
        <Avatar person={me} />
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Positioner align="end" sideOffset={6} className="z-50">
          <Menu.Popup className="w-56 rounded-lg border bg-popover p-1 text-popover-foreground shadow-md outline-none">
            <div className="mb-1 flex flex-col border-b px-2 py-1.5 text-xs">
              <span className="truncate font-medium">{shownName(me)}</span>
              {me.name && (
                <span className="truncate text-muted-foreground">
                  {me.email}
                </span>
              )}
            </div>
            <Menu.LinkItem href={PROFILE.href} className={ITEM}>
              <UserCircle className="size-4" />
              Profile
            </Menu.LinkItem>
            <form method="post" action="/logout">
              {/* The menu stays open: closing it would take the form away before it is sent. */}
              <Menu.Item
                nativeButton
                closeOnClick={false}
                render={<button type="submit" />}
                className={ITEM}
              >
                <SignOut className="size-4" />
                Log out
              </Menu.Item>
            </form>
          </Menu.Popup>
        </Menu.Positioner>
      </Menu.Portal>
    </Menu.Root>
  )
}
